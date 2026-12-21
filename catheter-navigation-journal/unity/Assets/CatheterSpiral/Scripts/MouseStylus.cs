using UnityEngine;

// Mouse test mode: moves this sphere with the mouse. Disable when using the pen.
public class MouseStylus : MonoBehaviour
{
    public Camera cam;
    public SpiralPath path;

    void Start()
    {
        var col = GetComponent<Collider>();
        if (col != null) col.enabled = false;
    }

    void Update()
    {
        if (cam == null) cam = Camera.main;
        if (cam == null) return;
        float z = path != null ? path.transform.position.z : 0f;
        Plane plane = new Plane(Vector3.forward, new Vector3(0f, 0f, z));
        Ray ray = cam.ScreenPointToRay(Input.mousePosition);
        float enter;
        if (plane.Raycast(ray, out enter)) transform.position = ray.GetPoint(enter);
    }
}
