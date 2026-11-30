import json
import os
import time
import uuid
import requests

COMFY_URL = os.environ.get("COMFY_URL", "http://127.0.0.1:8188")
WORKFLOW_PATH = os.environ.get("WORKFLOW_PATH", "/content/Unsaved Workflow api.json")


def upload_image_to_comfy(image_path: str) -> str:
    with open(image_path, "rb") as f:
        files = {"image": (os.path.basename(image_path), f, "image/jpeg")}
        resp = requests.post(f"{COMFY_URL}/upload/image", files=files, timeout=60)
    resp.raise_for_status()
    data = resp.json()
    return data.get("name", os.path.basename(image_path))


def run_outfit_workflow(
    first_photo_path: str,
    second_photo_path: str,
    prompt_text: str,
    out_path: str = "/content/hasil_comfy.png",
) -> str:
    with open(WORKFLOW_PATH, "r", encoding="utf-8") as f:
        wf = json.load(f)

    first_uploaded = upload_image_to_comfy(first_photo_path)
    second_uploaded = upload_image_to_comfy(second_photo_path)

    if "2" in wf and "inputs" in wf["2"]:
        wf["2"]["inputs"]["image"] = first_uploaded
    if "7" in wf and "inputs" in wf["7"]:
        wf["7"]["inputs"]["image"] = second_uploaded
    if "9" in wf and "inputs" in wf["9"]:
        for k in ("text", "prompt", "string"):
            if k in wf["9"]["inputs"]:
                wf["9"]["inputs"][k] = prompt_text
                break

    client_id = str(uuid.uuid4())
    q_resp = requests.post(
        f"{COMFY_URL}/prompt",
        json={"prompt": wf, "client_id": client_id},
        timeout=60,
    )
    q_resp.raise_for_status()
    prompt_id = q_resp.json()["prompt_id"]

    history_item = None
    for _ in range(180):
        h_resp = requests.get(f"{COMFY_URL}/history/{prompt_id}", timeout=30)
        h_resp.raise_for_status()
        hist = h_resp.json()
        if prompt_id in hist:
            history_item = hist[prompt_id]
            break
        time.sleep(2)

    if not history_item:
        raise TimeoutError("Proses di ComfyUI melewati batas waktu tunggu.")

    outputs = history_item.get("outputs", {})
    target_out = outputs.get("13") or next(
        (v for v in outputs.values() if isinstance(v, dict) and v.get("images")),
        None,
    )
    if not target_out or not target_out.get("images"):
        raise RuntimeError("Output gambar tidak ditemukan pada hasil ComfyUI.")

    img_info = target_out["images"][0]
    params = {
        "filename": img_info["filename"],
        "subfolder": img_info.get("subfolder", ""),
        "type": img_info.get("type", "output"),
    }
    img_resp = requests.get(f"{COMFY_URL}/view", params=params, timeout=60)
    img_resp.raise_for_status()

    with open(out_path, "wb") as out_f:
        out_f.write(img_resp.content)

    return out_path
