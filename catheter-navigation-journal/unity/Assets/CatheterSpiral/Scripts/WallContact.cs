using UnityEngine;

// Counts stylus contacts on a spiral wall.
public class WallContact : MonoBehaviour
{
    public string wallName;
    [Tooltip("Empty = count any collider")]
    public GameObject stylus;

    int touchingColliders;
    public bool IsTouching => touchingColliders > 0;
    public int ContactCount { get; private set; }

    public void ResetCounts() { ContactCount = 0; }

    bool IsStylus(Collision c)
    {
        if (stylus == null) return true;
        Transform t = c.collider.transform;
        return t == stylus.transform || t.IsChildOf(stylus.transform);
    }

    void OnCollisionEnter(Collision c)
    {
        if (!IsStylus(c)) return;
        if (touchingColliders == 0) ContactCount++;
        touchingColliders++;
    }

    void OnCollisionExit(Collision c)
    {
        if (!IsStylus(c)) return;
        touchingColliders = Mathf.Max(0, touchingColliders - 1);
    }

    void OnDisable() { touchingColliders = 0; }
}
