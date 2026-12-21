using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;
using UnityEngine.UI;

// Practice, sets 1-5, break, sets 6-10. Space start/stop, H next, R redo, C recentre.
public class TrialManager : MonoBehaviour
{
    public enum Experience { Novice, Intermediate, Expert }
    enum Phase { Ready, Recording, Recorded, Break, Finished }

    [Header("Participant")]
    public string subjectId = "4003";
    public Experience experience = Experience.Novice;
    public int priorProcedures = 0;

    [Header("Protocol")]
    public bool practiceSet = true;
    public int setsBeforeBreak = 5;
    public int setsAfterBreak = 5;
    public float breakSeconds = 60f;
    public SpiralShape[] shapesPerSet = { SpiralShape.Round };
    [Tooltip("Seeded by subject ID")]
    public bool shuffleShapes = false;
    [Range(0.5f, 1f)] public float completionFraction = 0.98f;
    public bool autoStopAtCentre = true;
    [Tooltip("Distance to start/end dot (units)")]
    public float markerTolerance = 1.0f;
        public float reversalThresholdDeg = 5f;

    [Header("References")]
    [Tooltip("Empty = use Path")]
    public SpiralPath[] spiralsPerSet = new SpiralPath[0];
        public SpiralPath path;
        public HapticPlugin hapticPlugin;
    [Tooltip("Mouse test only")]
    public Transform stylusOverride;

    [Header("Trace dots")]
    public bool showTrace = true;
    public float traceDotSize = 0.2f;
    public float traceSpacing = 0.08f;
    public Color traceColor = new Color(0.1f, 0.6f, 1f);

    [Header("Live read-outs")]
        public bool showLiveLine = true;
    public Text xText;          // Xposition
    public Text yText;          // Yposition
    public Text zText;          // Zposition
    public Text timerText;      // Timer
    public Text angleText;      // AngleState
    public Text magText;        // MagState

    [Header("Keys")]
    public KeyCode startStopKey = KeyCode.Space;
    public KeyCode nextKey = KeyCode.H;
    public KeyCode redoKey = KeyCode.R;
    public KeyCode recentreKey = KeyCode.C;

    // state
    Phase phase = Phase.Ready;
    int setNumber;                 // 0 = practice
    int shapeIndex;
    struct Item { public SpiralPath p; public SpiralShape s; }
    Item[] order;
    bool Multi => spiralsPerSet != null && spiralsPerSet.Length > 0;
    string Label => Multi ? path.gameObject.name : CurrentShape.ToString();
    readonly Dictionary<string, int> attempts = new Dictionary<string, int>();
    float breakEnds;
    bool anyTraceDone;
    string sessionFolder, traceFile;
    StreamWriter writer;
    float tStart;
    Transform stylus;
    readonly List<GameObject> dots = new List<GameObject>();
    Transform dotParent;
    Material dotMat;
    Vector3 lastDot;

    // per-trace metrics
    int samples, hint, reversals, offPathEvents, turnSkips, forceSamples;
    float maxFrac, maxS, maxProgDeg, pathLen, timeOffPath, sumSpeed, sumForce, maxForce, sumSq, maxErr;
    bool inReversal, wasOff, wasOther, havePrev;
    Vector3 prevPos;
    float[] binSum; int[] binCnt;
    int maxBin;

    static readonly CultureInfo IC = CultureInfo.InvariantCulture;
    string Root => Path.Combine(Application.streamingAssetsPath, "SpiralData");
    int TotalSets => setsBeforeBreak + setsAfterBreak;
    SpiralShape CurrentShape => order[shapeIndex].s;
    int Block => setNumber == 0 ? 0 : (setNumber <= setsBeforeBreak ? 1 : 2);

    void Start()
    {
        if (Multi) path = spiralsPerSet[0];
        if (path == null) path = FindAnyObjectByType<SpiralPath>();
        stylus = stylusOverride;
        if (stylus == null && hapticPlugin != null && hapticPlugin.CollisionMesh != null)
            stylus = hapticPlugin.CollisionMesh.transform;
        if (stylus == null) Debug.LogError("[TrialManager] No stylus: set Haptic Plugin or Stylus Override.");

        sessionFolder = Path.Combine(Root, $"{subjectId}_{DateTime.Now.ToString("yyyyMMdd", IC)}");
        Directory.CreateDirectory(sessionFolder);

        dotParent = new GameObject("TraceDots").transform;
        dotMat = new Material(Shader.Find("Sprites/Default")) { color = traceColor };

        setNumber = practiceSet ? 0 : 1;
        StartSet();
    }

    void StartSet()
    {
        var list = new List<Item>();
        if (Multi) { foreach (var sp in spiralsPerSet) if (sp != null) list.Add(new Item { p = sp, s = sp.shape }); }
        else foreach (var sh in shapesPerSet) list.Add(new Item { p = path, s = sh });
        order = list.ToArray();
        if (shuffleShapes && setNumber > 0)
        {
            var rng = new System.Random(subjectId.GetHashCode() * 31 + setNumber);
            for (int i = order.Length - 1; i > 0; i--) { int j = rng.Next(i + 1); var t = order[i]; order[i] = order[j]; order[j] = t; }
        }
        shapeIndex = 0;
        ShowShape();
    }

    void ShowShape()
    {
        path = order[shapeIndex].p;
        if (path.shape != CurrentShape) { path.shape = CurrentShape; path.Build(); }
        if (Multi) foreach (var sp in spiralsPerSet) if (sp != null) sp.SetHighlight(sp == path);
        ClearDots();
        phase = Phase.Ready;
    }

    // live values
    Vector2 liveLocal; float liveZ, liveErr, liveProgDeg, liveTime, lastDuration; int liveTurn;

    void UpdateLive()
    {
        if (stylus == null || path == null) return;
        if (phase != Phase.Recording)
        {
            var h = path.Project(stylus.position, -1);
            liveLocal = h.local; liveErr = h.signedErr; liveProgDeg = h.p * Mathf.Rad2Deg; liveTurn = h.turn;
        }
        liveZ = stylus.position.z;
        liveTime = phase == Phase.Recording ? Time.time - tStart : lastDuration;

        if (xText) xText.text = liveLocal.x.ToString("00.000", IC);
        if (yText) yText.text = liveLocal.y.ToString("00.000", IC);
        if (zText) zText.text = liveZ.ToString("00.000", IC);
        if (timerText) timerText.text = TimeSpan.FromSeconds(liveTime).ToString(@"mm\:ss\.fff");
        if (angleText) angleText.text = liveProgDeg.ToString("0000.0", IC);
        if (magText) magText.text = liveErr.ToString("+0.000;-0.000", IC);
    }

    void Update()
    {
        UpdateLive();
        if (phase == Phase.Break)
        {
            if (Time.time >= breakEnds) { phase = Phase.Ready; }
            return;
        }
        if (Input.GetKeyDown(startStopKey))
        {
            if (phase == Phase.Ready)
            {
                if (stylus != null && Vector3.Distance(stylus.position, path.WorldPointAtFraction(0f)) <= markerTolerance) BeginTrace();
                else { notOnStartUntil = Time.time + 2f; }
            }
            else if (phase == Phase.Recording) EndTrace();
        }
        if (Input.GetKeyDown(nextKey) && phase == Phase.Recorded) Next();
        if (Input.GetKeyDown(redoKey) && phase == Phase.Recorded) { ClearDots(); phase = Phase.Ready; }
        if (Input.GetKeyDown(recentreKey) && phase == Phase.Ready && !anyTraceDone && stylus != null)
        {
            Vector3 p = path.transform.position;
            Vector3 shift = new Vector3(stylus.position.x - p.x, stylus.position.y - p.y, 0f);
            if (Multi) { foreach (var sp in spiralsPerSet) if (sp != null) sp.transform.position += shift; }
            else path.transform.position += shift;
            Debug.Log("[TrialManager] Spiral(s) re-centred on the ball.");
        }
    }

    void Next()
    {
        shapeIndex++;
        if (shapeIndex < order.Length) { ShowShape(); return; }

        // set finished
        if (setNumber >= TotalSets) { phase = Phase.Finished; ClearDots(); Debug.Log("[TrialManager] Session complete."); return; }
        bool breakNow = setNumber == setsBeforeBreak;
        setNumber++;
        StartSet();
        if (breakNow) { phase = Phase.Break; breakEnds = Time.time + breakSeconds; }
    }

    // recording
    void BeginTrace()
    {
        string key = setNumber + "_" + Label;
        int a; attempts.TryGetValue(key, out a); a++; attempts[key] = a;

        string setLabel = setNumber == 0 ? "practice" : $"set{setNumber:00}";
        traceFile = Path.Combine(sessionFolder, $"{subjectId}_{setLabel}_{Label}_a{a}_{DateTime.Now.ToString("HHmmss", IC)}.csv");
        writer = new StreamWriter(traceFile, false, Encoding.UTF8);
        writer.WriteLine($"# subject={subjectId},experience={experience},prior_procedures={priorProcedures},set={setNumber}," +
                         $"block={Block},shape={CurrentShape},spiral={path.gameObject.name},attempt={a},turns={path.turns},outer_r={F(path.outerRadius)}," +
                         $"inner_r={F(path.innerRadius)},path_width={F(path.pathWidth)},clockwise={path.clockwise}," +
                         $"haptic_walls={path.hapticWalls},inward={path.inward},dt={F(Time.fixedDeltaTime, 4)},units=unity");
        writer.WriteLine("time_s,x,y,z,local_x,local_y,progress_len,progress_frac,progress_deg,turn,signed_err,abs_err," +
                         "on_path,other_turn_closer,speed_units_s,device_speed_mms,force_N,touch_inner,touch_outer");

        samples = reversals = offPathEvents = turnSkips = forceSamples = 0;
        maxFrac = maxS = maxProgDeg = pathLen = timeOffPath = sumSpeed = sumForce = maxForce = sumSq = maxErr = 0f;
        inReversal = wasOff = wasOther = havePrev = false;
        hint = -1;
        int nb = Mathf.Max(1, 360 * path.turns);
        binSum = new float[nb]; binCnt = new int[nb]; maxBin = 0;
        if (path.InnerWall) path.InnerWall.ResetCounts();
        if (path.OuterWall) path.OuterWall.ResetCounts();
        ClearDots();

        hint = 0;   // start from the beginning

        tStart = Time.time;
        phase = Phase.Recording;
        anyTraceDone = true;
    }

    void FixedUpdate()
    {
        if (phase != Phase.Recording || stylus == null) return;

        Vector3 pos = stylus.position;
        var h = path.Project(pos, hint);
        hint = h.index;
        liveLocal = h.local; liveErr = h.signedErr; liveProgDeg = h.p * Mathf.Rad2Deg; liveTurn = h.turn;
        float dt = Time.fixedDeltaTime;
        float t = Time.time - tStart;

        float speed = havePrev ? Vector2.Distance(new Vector2(pos.x, pos.y), new Vector2(prevPos.x, prevPos.y)) / dt : 0f;
        float devSpeed = hapticPlugin != null && stylusOverride == null ? hapticPlugin.CurrentVelocity.magnitude : 0f;
        float force = hapticPlugin != null && stylusOverride == null ? hapticPlugin.MagForce : 0f;
        bool tIn = path.InnerWall != null && path.InnerWall.IsTouching;
        bool tOut = path.OuterWall != null && path.OuterWall.IsTouching;
        bool onPath = h.absErr <= path.pathWidth * 0.5f;
        float progDeg = h.p * Mathf.Rad2Deg;

        // metrics
        samples++;
        sumSq += h.absErr * h.absErr;
        if (h.absErr > maxErr) maxErr = h.absErr;
        int bin = Mathf.Clamp(Mathf.FloorToInt(progDeg), 0, binSum.Length - 1);
        binSum[bin] += h.absErr; binCnt[bin]++; if (bin > maxBin) maxBin = bin;
        if (havePrev) pathLen += Vector2.Distance(new Vector2(pos.x, pos.y), new Vector2(prevPos.x, prevPos.y));
        sumSpeed += speed;
        if (force > maxForce) maxForce = force;
        if (tIn || tOut) { sumForce += force; forceSamples++; }
        if (!onPath) timeOffPath += dt;
        if (!onPath && !wasOff) offPathEvents++;
        wasOff = !onPath;
        if (h.otherTurnCloser && !wasOther) turnSkips++;
        wasOther = h.otherTurnCloser;
        if (h.s > maxS) { maxS = h.s; maxFrac = h.frac; }
        if (progDeg > maxProgDeg) maxProgDeg = progDeg;
        bool reversing = progDeg < maxProgDeg - reversalThresholdDeg;
        if (reversing && !inReversal) reversals++;
        inReversal = reversing;

        writer.WriteLine(string.Join(",",
            F(t, 4), F(pos.x), F(pos.y), F(pos.z), F(h.local.x), F(h.local.y),
            F(h.s), F(h.frac, 5), F(progDeg, 2), h.turn.ToString(IC), F(h.signedErr), F(h.absErr),
            onPath ? "1" : "0", h.otherTurnCloser ? "1" : "0", F(speed, 4), F(devSpeed, 3), F(force, 4),
            tIn ? "1" : "0", tOut ? "1" : "0"));

        if (showTrace && (!havePrev || Vector3.Distance(pos, lastDot) >= traceSpacing)) SpawnDot(pos);

        prevPos = pos; havePrev = true;
        if (autoStopAtCentre && t > 0.5f && h.frac >= completionFraction &&
            Vector3.Distance(pos, path.WorldPointAtFraction(1f)) <= markerTolerance) EndTrace();
    }

    void EndTrace()
    {
        if (phase != Phase.Recording) return;
        phase = Phase.Recorded;
        writer.Flush(); writer.Close(); writer = null;

        float duration = Time.time - tStart;
        lastDuration = duration;
        int n = Mathf.Max(1, samples);
        bool completed = maxFrac >= completionFraction;

        // error score: mean error per degree, empty bins take the previous value
        float[] perDeg = new float[maxBin + 1];
        float prev = 0f;
        for (int b = 0; b <= maxBin; b++) { if (binCnt[b] > 0) prev = binSum[b] / binCnt[b]; perDeg[b] = prev; }
        float es = Mean(perDeg, 0, maxBin + 1);
        var esTurn = new string[path.turns];
        for (int k = 0; k < path.turns; k++)
        {
            int lo = k * 360, hi = Mathf.Min((k + 1) * 360, maxBin + 1);
            esTurn[k] = hi > lo ? F(Mean(perDeg, lo, hi)) : "";
        }

        string summary = Path.Combine(Root, "summary.csv");
        bool newFile = !File.Exists(summary);
        using (var sw = new StreamWriter(summary, true, Encoding.UTF8))
        {
            if (newFile)
            {
                var hd = new StringBuilder("subject,experience,prior_procedures,date,set,block,shape,spiral,order_in_set,attempt,completed," +
                                           "completion_time_s,max_progress_frac,samples,error_score,");
                for (int k = 1; k <= path.turns; k++) hd.Append($"error_score_turn{k},");
                hd.Append("rmse,max_err,time_off_path_s,off_path_events,path_length,ideal_length,path_efficiency," +
                          "mean_speed_units_s,reversals,turn_skips,contacts_inner,contacts_outer,mean_contact_force_N,max_force_N," +
                          "turns,outer_r,inner_r,path_width,inward,haptic_walls,file");
                sw.WriteLine(hd.ToString());
            }
            int attempt = attempts[setNumber + "_" + Label];
            float ideal = maxS;
            var row = new StringBuilder();
            row.Append($"{subjectId},{experience},{priorProcedures},{DateTime.Now.ToString("yyyy-MM-dd", IC)},{setNumber},{Block}," +
                       $"{CurrentShape},{path.gameObject.name},{shapeIndex + 1},{attempt},{(completed ? 1 : 0)},{F(duration, 3)},{F(maxFrac, 4)},{samples},{F(es)},");
            foreach (var e in esTurn) row.Append(e).Append(',');
            row.Append($"{F(Mathf.Sqrt(sumSq / n))},{F(maxErr)},{F(timeOffPath, 3)},{offPathEvents},{F(pathLen)},{F(ideal)}," +
                       $"{F(pathLen > 0 ? ideal / pathLen : 0)},{F(sumSpeed / n)},{reversals},{turnSkips}," +
                       $"{(path.InnerWall ? path.InnerWall.ContactCount : 0)},{(path.OuterWall ? path.OuterWall.ContactCount : 0)}," +
                       $"{F(forceSamples > 0 ? sumForce / forceSamples : 0, 4)},{F(maxForce, 4)}," +
                       $"{path.turns},{F(path.outerRadius)},{F(path.innerRadius)},{F(path.pathWidth)},{(path.inward ? 1 : 0)},{(path.hapticWalls ? 1 : 0)}," +
                       $"{Path.GetFileName(traceFile)}");
            sw.WriteLine(row.ToString());
        }
        Debug.Log($"[TrialManager] Set {setNumber} {Label}: {(completed ? "completed" : "stopped")} in {duration:F1}s, error score {es:F3}");
    }

    static float Mean(float[] a, int lo, int hi)
    {
        if (hi <= lo) return 0f;
        float s = 0f; for (int i = lo; i < hi; i++) s += a[i];
        return s / (hi - lo);
    }

    // trace dots
    void SpawnDot(Vector3 p)
    {
        var d = GameObject.CreatePrimitive(PrimitiveType.Sphere);
        Destroy(d.GetComponent<Collider>());
        d.GetComponent<MeshRenderer>().sharedMaterial = dotMat;
        d.transform.SetParent(dotParent, false);
        d.transform.position = new Vector3(p.x, p.y, path.transform.position.z + path.drawBehind * 0.5f);
        d.transform.localScale = Vector3.one * traceDotSize;
        dots.Add(d);
        lastDot = p;
    }

    void ClearDots()
    {
        foreach (var d in dots) if (d != null) Destroy(d);
        dots.Clear();
    }

    // status box
    GUIStyle style;
    float notOnStartUntil;
    void OnGUI()
    {
        if (style == null) { style = new GUIStyle(GUI.skin.box) { fontSize = 18, alignment = TextAnchor.UpperLeft }; }
        string set = setNumber == 0 ? "PRACTICE" : $"Set {setNumber}/{TotalSets}";
        string state;
        switch (phase)
        {
            case Phase.Ready: state = Time.time < notOnStartUntil ? "Move the ball ONTO the GREEN dot first, then press SPACE"
                                                                  : "Put the ball on the GREEN dot, then press SPACE"; break;
            case Phase.Recording: state = "RECORDING - trace to the RED dot (SPACE to stop)"; break;
            case Phase.Recorded: state = "Saved. Press H for the next spiral (R = redo)"; break;
            case Phase.Break: state = $"BREAK - {Mathf.CeilToInt(breakEnds - Time.time)} s"; break;
            default: state = "Session complete. Thank you!"; break;
        }
        string shapeTxt = phase == Phase.Finished ? "" : $"   {(Multi ? "Spiral" : "Shape")} {shapeIndex + 1}/{order.Length}: {Label}";
        string live = showLiveLine
            ? $"\nX {liveLocal.x:+0.00;-0.00}  Y {liveLocal.y:+0.00;-0.00}   Error {liveErr:+0.000;-0.000}   Progress {liveProgDeg:0}°  Turn {liveTurn}   Time {liveTime:0.0}s"
            : "";
        GUI.Box(new Rect(10, 10, 760, showLiveLine ? 88 : 60), $"Subject {subjectId} ({experience})   {set}{shapeTxt}\n{state}{live}", style);
    }

    void OnDisable() { if (writer != null) { writer.Flush(); writer.Close(); writer = null; } }

    static string F(float v, int d = 4) => v.ToString("F" + d, IC);
}
