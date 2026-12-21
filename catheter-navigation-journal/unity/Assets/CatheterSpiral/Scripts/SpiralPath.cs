using System.Collections.Generic;
using UnityEngine;

public enum SpiralShape { Round, Square, Oval }

// Spiral path: draws the band and markers, and measures distance from the ball to the path.
public class SpiralPath : MonoBehaviour
{
    [Header("Shape")]
    public SpiralShape shape = SpiralShape.Round;
    [Min(1)] public int turns = 3;
    [Tooltip("Outer radius (units)")]
    public float outerRadius = 6f;
    [Tooltip("Inner radius (units)")]
    public float innerRadius = 1.5f;
    [Tooltip("Start angle, deg (90 = top)")]
    public float startAngleDeg = 90f;
    public bool clockwise = true;
    [Tooltip("On = outside to centre, off = centre to outside")]
    public bool inward = true;
    [Tooltip("Square only")]
    [Range(2f, 20f)] public float squareness = 6f;
    [Tooltip("Oval only")]
    public float ovalWidth = 1.5f;
    public float ovalHeight = 1.0f;
    [Range(90, 1440)] public int samplesPerTurn = 360;

    [Header("Look")]
    [Tooltip("Band width (~ ball diameter)")]
    public float pathWidth = 1.0f;
    public Color pathColor = new Color(0.22f, 0.22f, 0.28f);
    [Tooltip("Band offset behind the ball (+Z)")]
    public float drawBehind = 0.5f;
    public bool showMarkers = true;
    public float markerSize = 0.6f;

    [Header("Placement")]
        public HapticPlugin hapticPlugin;
    public bool alignToStylusPlane = true;

    [Header("Haptic walls (optional)")]
    public bool hapticWalls = false;
    public float wallClearance = 0.1f;
    public float wallThickness = 0.3f;
    public float wallDepth = 3f;
    [Range(0, 1)] public float stiffness = 1f;
    [Range(0, 1)] public float damping = 0.5f;
    [Range(0, 1)] public float friction = 0.3f;
    [Range(0, 1)] public float viscosity = 0f;
    [Tooltip("N, 0 = off, keep < 0.88")]
    [Range(0, 3)] public float popThroughN = 0f;

    public WallContact InnerWall { get; private set; }

    LineRenderer band;
    GameObject startMarker, endMarker;
    bool highlighted = true;

    public void SetHighlight(bool on)
    {
        highlighted = on;
        if (band != null)
        {
            Color c = pathColor; if (!on) c.a = 0.25f;
            band.startColor = band.endColor = c;
        }
        if (startMarker != null) startMarker.SetActive(on);
        if (endMarker != null) endMarker.SetActive(on);
    }
    public WallContact OuterWall { get; private set; }

    // geometry (local, z = 0)
    readonly List<Vector3> pts = new List<Vector3>();
    readonly List<float> cum = new List<float>();   // arc length
    readonly List<float> prog = new List<float>();  // radians travelled

    public int SampleCount => pts.Count;
    public float TotalLength => cum.Count > 0 ? cum[cum.Count - 1] : 0f;
    public float TotalSweep => 2f * Mathf.PI * turns;
    public float Pitch => Mathf.Abs(outerRadius - innerRadius) / turns;

    public struct Hit
    {
        public int index;          // nearest segment
        public float s;            // arc length
        public float frac;         // 0..1
        public float p;            // radians
        public int turn;           // 1 = outermost
        public float signedErr;    // + = outward
        public float absErr;
        public bool otherTurnCloser; // nearer another turn
        public Vector2 local;
    }

    Vector3 Point(float p)
    {
        float R = inward ? outerRadius - (outerRadius - innerRadius) * p / TotalSweep
                         : innerRadius + (outerRadius - innerRadius) * p / TotalSweep;
        float a = startAngleDeg * Mathf.Deg2Rad + (clockwise ? -p : p);
        float c = Mathf.Cos(a), s = Mathf.Sin(a);
        switch (shape)
        {
            case SpiralShape.Square:
                float k = 1f / Mathf.Pow(Mathf.Pow(Mathf.Abs(c), squareness) + Mathf.Pow(Mathf.Abs(s), squareness), 1f / squareness);
                return new Vector3(R * k * c, R * k * s, 0f);
            case SpiralShape.Oval:
                return new Vector3(ovalWidth * R * c, ovalHeight * R * s, 0f);
            default:
                return new Vector3(R * c, R * s, 0f);
        }
    }

    void Sample()
    {
        pts.Clear(); cum.Clear(); prog.Clear();
        int n = Mathf.Max(16, samplesPerTurn * turns);
        float total = 0f;
        for (int i = 0; i <= n; i++)
        {
            float p = TotalSweep * i / n;
            Vector3 q = Point(p);
            if (i > 0) total += Vector3.Distance(q, pts[i - 1]);
            pts.Add(q); cum.Add(total); prog.Add(p);
        }
    }

    Vector3 Tangent(int i)
    {
        int a = Mathf.Max(0, i - 1), b = Mathf.Min(pts.Count - 1, i + 1);
        return (pts[b] - pts[a]).normalized;
    }

    Vector3 OutwardNormal(int i)
    {
        Vector3 t = Tangent(i);
        Vector3 n = new Vector3(t.y, -t.x, 0f);
        if (Vector3.Dot(n, pts[i]) < 0f) n = -n;
        return n;
    }

    public Vector3 WorldPointAtFraction(float f)
    {
        if (pts.Count == 0) Sample();
        int i = Mathf.Clamp(Mathf.RoundToInt(f * (pts.Count - 1)), 0, pts.Count - 1);
        return transform.TransformPoint(pts[i]);
    }

    // nearest point; search around hintIndex (-1 = whole path)
    public Hit Project(Vector3 worldPos, int hintIndex)
    {
        if (pts.Count == 0) Sample();
        Vector3 l = transform.InverseTransformPoint(worldPos);
        Vector2 q = new Vector2(l.x, l.y);
        int window = hintIndex < 0 ? pts.Count : Mathf.Max(8, samplesPerTurn / 2);

        Hit near = Nearest(q, hintIndex, window);
        if (hintIndex >= 0)
        {
            Hit global = Nearest(q, -1, pts.Count);
            near.otherTurnCloser = Mathf.Abs(global.p - near.p) > Mathf.PI && global.absErr + 1e-4f < near.absErr;
        }
        near.local = q;
        return near;
    }

    Hit Nearest(Vector2 q, int hint, int window)
    {
        int lo = hint < 0 ? 0 : Mathf.Max(0, hint - window);
        int hi = hint < 0 ? pts.Count - 1 : Mathf.Min(pts.Count - 1, hint + window);
        float best = float.MaxValue; int bi = lo; float bt = 0f;
        for (int i = lo; i < hi; i++)
        {
            Vector2 a = pts[i], b = pts[i + 1], ab = b - a;
            float len2 = ab.sqrMagnitude;
            float t = len2 > 0f ? Mathf.Clamp01(Vector2.Dot(q - a, ab) / len2) : 0f;
            float d = (q - (a + t * ab)).sqrMagnitude;
            if (d < best) { best = d; bi = i; bt = t; }
        }
        Vector2 A = pts[bi], B = pts[Mathf.Min(bi + 1, pts.Count - 1)];
        Vector2 c = A + bt * (B - A);
        Vector2 off = q - c;
        Vector3 n3 = OutwardNormal(bi);
        float dist = Mathf.Sqrt(best);

        Hit h = new Hit();
        h.index = bi;
        h.s = Mathf.Lerp(cum[bi], cum[Mathf.Min(bi + 1, cum.Count - 1)], bt);
        h.frac = TotalLength > 0f ? h.s / TotalLength : 0f;
        h.p = Mathf.Lerp(prog[bi], prog[Mathf.Min(bi + 1, prog.Count - 1)], bt);
        h.turn = Mathf.Clamp(Mathf.FloorToInt(h.p / (2f * Mathf.PI)) + 1, 1, turns);
        h.absErr = dist;
        h.signedErr = Vector2.Dot(off, new Vector2(n3.x, n3.y)) >= 0f ? dist : -dist;
        return h;
    }

    // build
    void Start()
    {
        if (alignToStylusPlane && hapticPlugin != null && hapticPlugin.isActiveAndEnabled && hapticPlugin.CollisionMesh != null)
        {
            Vector3 pos = transform.position;
            pos.z = hapticPlugin.CollisionMesh.transform.position.z;
            transform.position = pos;
        }
        Build();
    }

    [ContextMenu("Rebuild")]
    public void Build()
    {
        for (int i = transform.childCount - 1; i >= 0; i--)
        {
            GameObject c = transform.GetChild(i).gameObject;
            if (Application.isPlaying) Destroy(c); else DestroyImmediate(c);
        }
        InnerWall = OuterWall = null;
        Sample();

        if (pathWidth >= Pitch)
            Debug.LogWarning("[SpiralPath] The band is wider than the gap between turns, so the turns will touch. " +
                             "Increase outerRadius or reduce pathWidth / turns.");

        MakeBand();
        if (showMarkers)
        {
            startMarker = MakeMarker("StartMarker", pts[0], new Color(0.16f, 0.62f, 0.29f));
            endMarker = MakeMarker("EndMarker", pts[pts.Count - 1], new Color(0.75f, 0.22f, 0.17f));
        }
        if (hapticWalls)
        {
            GameObject stylus = hapticPlugin != null ? hapticPlugin.CollisionMesh : null;
            float d = pathWidth * 0.5f + wallClearance + wallThickness * 0.5f;
            InnerWall = MakeWall("InnerWall", -d, stylus);
            OuterWall = MakeWall("OuterWall", +d, stylus);
        }
        SetHighlight(highlighted);
    }

    void MakeBand()
    {
        var go = new GameObject("PathBand");
        go.transform.SetParent(transform, false);
        var lr = go.AddComponent<LineRenderer>();
        band = lr;
        lr.useWorldSpace = false;
        lr.positionCount = pts.Count;
        for (int i = 0; i < pts.Count; i++) lr.SetPosition(i, pts[i] + new Vector3(0f, 0f, drawBehind));
        lr.startWidth = lr.endWidth = pathWidth;
        lr.numCornerVertices = 4;
        lr.numCapVertices = 4;
        lr.material = MakeMaterial("Sprites/Default", pathColor);
        lr.startColor = lr.endColor = pathColor;
    }

    GameObject MakeMarker(string name, Vector3 localPos, Color c)
    {
        var go = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        go.name = name;
        var col = go.GetComponent<Collider>();
        if (Application.isPlaying) Destroy(col); else DestroyImmediate(col);
        go.transform.SetParent(transform, false);
        go.transform.localPosition = localPos + new Vector3(0f, 0f, drawBehind - 0.05f);
        go.transform.localScale = Vector3.one * markerSize;
        go.GetComponent<MeshRenderer>().sharedMaterial = MakeMaterial("Standard", c);
        return go;
    }

    WallContact MakeWall(string name, float offset, GameObject stylus)
    {
        var go = new GameObject(name);
        go.transform.SetParent(transform, false);
        Mesh mesh = WallMesh(offset);
        go.AddComponent<MeshFilter>().sharedMesh = mesh;
        go.AddComponent<MeshRenderer>().sharedMaterial = MakeMaterial("Standard", new Color(0.8f, 0.3f, 0.3f));
        var mc = go.AddComponent<MeshCollider>();
        mc.convex = false;
        mc.sharedMesh = mesh;
        var rb = go.AddComponent<Rigidbody>();
        rb.isKinematic = true;
        rb.useGravity = false;
        var hm = go.AddComponent<HapticMaterial>();
        hm.hStiffness = stiffness; hm.hDamping = damping;
        hm.hFrictionS = friction; hm.hFrictionD = friction;
        hm.hViscosity = viscosity; hm.hPopthAbs = popThroughN; hm.hMass = 1f;
        var wc = go.AddComponent<WallContact>();
        wc.wallName = name;
        wc.stylus = stylus;
        return wc;
    }

    Mesh WallMesh(float offset)
    {
        int n = pts.Count;
        float ht = wallThickness * 0.5f, zF = -wallDepth * 0.5f, zB = wallDepth * 0.5f;
        var inner = new Vector3[n]; var outer = new Vector3[n]; var nrm = new Vector3[n];
        for (int i = 0; i < n; i++)
        {
            nrm[i] = OutwardNormal(i);
            inner[i] = pts[i] + nrm[i] * (offset - ht);
            outer[i] = pts[i] + nrm[i] * (offset + ht);
        }
        var v = new List<Vector3>(); var t = new List<int>();
        System.Action<Vector3, Vector3, Vector3, Vector3, Vector3> quad = (a, b, c, d, outward) =>
        {
            if (Vector3.Dot(Vector3.Cross(b - a, c - a), outward) < 0f) { Vector3 tmp = b; b = d; d = tmp; }
            int k = v.Count;
            v.Add(a); v.Add(b); v.Add(c); v.Add(d);
            t.Add(k); t.Add(k + 1); t.Add(k + 2); t.Add(k); t.Add(k + 2); t.Add(k + 3);
        };
        Vector3 zf = new Vector3(0, 0, zF), zb = new Vector3(0, 0, zB);
        for (int i = 0; i < n - 1; i++)
        {
            int j = i + 1;
            Vector3 on = (nrm[i] + nrm[j]).normalized;
            quad(inner[i] + zf, inner[i] + zb, inner[j] + zb, inner[j] + zf, -on);
            quad(outer[i] + zf, outer[i] + zb, outer[j] + zb, outer[j] + zf, on);
            quad(inner[i] + zf, outer[i] + zf, outer[j] + zf, inner[j] + zf, Vector3.back);
            quad(inner[i] + zb, outer[i] + zb, outer[j] + zb, inner[j] + zb, Vector3.forward);
        }
        quad(inner[0] + zf, inner[0] + zb, outer[0] + zb, outer[0] + zf, -Tangent(0));
        quad(inner[n - 1] + zf, inner[n - 1] + zb, outer[n - 1] + zb, outer[n - 1] + zf, Tangent(n - 1));

        var m = new Mesh { name = "SpiralWall" };
        if (v.Count > 65000) m.indexFormat = UnityEngine.Rendering.IndexFormat.UInt32;
        m.SetVertices(v);
        m.SetTriangles(t, 0);
        m.RecalculateNormals();
        m.RecalculateBounds();
        return m;
    }

    static Material MakeMaterial(string shaderName, Color c)
    {
        Shader s = Shader.Find(shaderName);
        if (s == null) s = Shader.Find("Standard");
        return new Material(s) { color = c };
    }

    void OnDrawGizmosSelected()
    {
        if (pts.Count == 0) Sample();
        Gizmos.color = Color.yellow;
        for (int i = 1; i < pts.Count; i++)
            Gizmos.DrawLine(transform.TransformPoint(pts[i - 1]), transform.TransformPoint(pts[i]));
    }

    void OnValidate() { if (pts.Count > 0) Sample(); }
}
