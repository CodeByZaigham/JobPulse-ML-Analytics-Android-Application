"""Call the FastAPI backend from inside the dashboard, for the Android work."""
import json

import streamlit as st

from jobpulse_ui import ROOT, data, layout

PREFIX = "/api/v1"


@st.cache_resource(show_spinner="Starting the API...")
def client():
    from fastapi.testclient import TestClient

    from backend.app.main import create_app

    session = TestClient(create_app(ROOT))
    session.__enter__()  # runs the startup checks; kept open for the dashboard's lifetime
    return session


layout.header("API explorer",
              "Send real requests to the FastAPI app that the Android client will call. "
              "It runs inside the dashboard, so no server is needed here.")

spec = data.read_json("backend/openapi.json")
operations = {path: item["get"] for path, item in spec["paths"].items() if "get" in item}
path = st.selectbox("Endpoint", list(operations),
                    index=list(operations).index(f"{PREFIX}/dashboard")
                    if f"{PREFIX}/dashboard" in operations else 0)
operation = operations[path]
if operation.get("description"):
    st.caption(operation["description"])

snap = data.snapshot()
examples = {"segment_type": "province", "segment_id": "ON", "dimension": "provinces"}
query, url = {}, path
parameters = operation.get("parameters", [])
for column, parameter in zip(st.columns(max(len(parameters), 1)), parameters):
    name, schema = parameter["name"], parameter.get("schema", {})
    if "$ref" in schema:
        schema = spec["components"]["schemas"][schema["$ref"].split("/")[-1]]
    options = schema.get("enum") or next(
        (part["enum"] for part in schema.get("anyOf", []) if "enum" in part), None)
    required = parameter.get("required", False)
    label = f"{name} *" if required else name
    key = f"{path}:{name}"
    if options:
        choices = options if required else ["", *options]
        value = column.selectbox(label, choices, key=key)
    else:
        value = column.text_input(label, examples.get(name, "") if required else "", key=key)
    if parameter["in"] == "path":
        url = url.replace("{" + name + "}", value.strip() or "-")
    elif value.strip():
        query[name] = value.strip()

response = client().get(url, params=query)
relative = str(response.request.url).split(PREFIX + "/", 1)
st.markdown("**Request**")
st.code(f"GET {response.request.url.raw_path.decode()}", language="http")
left, right = st.columns(2)
left.metric("Status", response.status_code, border=True)
right.metric("Data snapshot", response.headers.get("X-JobPulse-Snapshot", "-"), border=True)
st.markdown("**Response**")
body = response.json()
st.json(body, expanded=2)
st.download_button("Download JSON", json.dumps(body, indent=2), "response.json",
                   "application/json")

st.subheader("For the Android app")
suffix = relative[1] if len(relative) == 2 else ""
st.markdown(f"""
| Client | Retrofit base URL |
|---|---|
| Android Studio emulator | `http://10.0.2.2:8000{PREFIX}/` |
| USB device after `adb reverse tcp:8000 tcp:8000` | `http://127.0.0.1:8000{PREFIX}/` |

Relative path for this request: `{suffix or "(system endpoint, outside the versioned base URL)"}`

Default forecast model: `{snap.metadata.default_model}`. Start the real server with
`python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`.
""")
st.download_button("Download the OpenAPI contract", json.dumps(spec, indent=2), "openapi.json",
                   "application/json")
