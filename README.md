# MAGUS Decision Server (Unity-facing)

Lightweight FastAPI service that scores goal-oriented action candidates and returns the best choice. Designed for Unity integration over HTTP or WebSocket. Uses a MAGUS-compatible scoring approach with modulators and is structured to allow drop-in MeTTa/Hyperon evaluation later.

## Endpoints

- `GET /healthz` – health status and version
- `POST /api/v1/decision` – score candidates (JSON)
- `WS /ws/decision` – streaming scoring over WebSocket

### Request (shared by REST and WS)

```
{
  "agentId": "npc-42",
  "timestamp": 123456.0,
  "goals": [
    {"name":"explore","priority":0.8,"weight":0.5},
    {"name":"survive","priority":0.9,"weight":0.5}
  ],
  "modulators": [{"name":"arousal","value":0.3}],
  "candidates": [
    {"name":"move_to_cube","expectedUtility":0.62},
    {"name":"examine_cube","expectedUtility":0.74},
    {"name":"pick_up_cube","expectedUtility":0.68}
  ]
}
```

If `expectedUtility` is omitted, you may provide:

```
{
  "name": "move_to_cube",
  "goalSatisfactions": { "explore": 0.8, "survive": 0.4 }
}
```

### Response

```
{
  "scores": [
    {"name":"examine_cube","score":0.81},
    {"name":"pick_up_cube","score":0.72},
    {"name":"move_to_cube","score":0.66}
  ],
  "best": {"name":"examine_cube","score":0.81}
}
```

## Run Locally

```
python -m venv .venv
. .venv/bin/activate     # or .venv\Scripts\activate on Windows
pip install -r neoterics/magus_server/requirements.txt
uvicorn neoterics.magus_server.main:app --host 0.0.0.0 --port 8080 --reload
```

Open: `http://localhost:8080/docs` for Swagger UI.

## Unity Integration

### HTTP (UnityWebRequest)

```csharp
using UnityEngine;
using UnityEngine.Networking;
using System.Text;

IEnumerator DecideCoroutine(string json)
{
    var req = new UnityWebRequest("http://<host>:8080/api/v1/decision", "POST");
    byte[] bodyRaw = Encoding.UTF8.GetBytes(json);
    req.uploadHandler = new UploadHandlerRaw(bodyRaw);
    req.downloadHandler = new DownloadHandlerBuffer();
    req.SetRequestHeader("Content-Type", "application/json");
    yield return req.SendWebRequest();

    if (req.result == UnityWebRequest.Result.Success)
        Debug.Log($"Decision: {req.downloadHandler.text}");
    else
        Debug.LogError(req.error);
}
```

### WebSocket (recommended)

- .NET/Mono targets: `System.Net.WebSockets.ClientWebSocket` (not for WebGL)
- WebGL: use a WS package (e.g., NativeWebSocket) and send/receive the same JSON payloads.

## MAGUS/MeTTa Integration (Optional)

This MVP computes base utility and applies modulators in Python to mirror MAGUS M3 behavior (see `neoterics/metta-magus/Milestone_3/core/scoring-v2.metta`).

To enable MeTTa later:
- Install Hyperon 0.2.x in a Linux environment (WSL/Ubuntu often required on Windows).
- Set `MAGUS_USE_METTA=1` in the environment before launching the server.
- Extend `MagusEngine._init_metta` to load MAGUS modules (types.metta, scoring-v2.metta) and bind candidate considerations as OperationAtoms.

## Deploy on EC2

- Create a venv and install `requirements.txt`.
- Run with uvicorn/gunicorn (example):

```
uvicorn neoterics.magus_server.main:app --host 0.0.0.0 --port 8080 --workers 2
```

- Optionally create a systemd unit and open security group port 8080 or front with Nginx.

## Notes

- CORS is wide-open for development; restrict in production.
- Hyperon is not required to run this MVP.
- The internal engine mirrors MAGUS naming to ease future MeTTa swap-in.
