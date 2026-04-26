import requests
import json
import os
import shutil
import time
import random
from datetime import datetime

# --- Configuration ---
COMFYUI_API_URL = "http://172.16.1.3:8188"  # 根據實際環境調整
DELIVERY_DIR = os.path.expanduser("~/.hermes/hermes-agent/output")
# 物理保底路徑：當 API /view 接口 404 時，直接從 Windows 磁碟抓取
PHYSICAL_OUTPUT_DIR = "/mnt/c/AI/ComfyUIv0310/output/LTX2.3"

def ensure_dir(path):
    if not os.path.exists(path):
        os.makedirs(path, exist_ok=True)

def inject_inputs(workflow, image_path, prompt, duration):
    """將使用者輸入注入到工作流 JSON 節點中，並實作種子隨機化以防止快取"""
    # 1. 注入基礎參數
    workflow["149"]["inputs"]["image"] = os.path.basename(image_path)
    workflow["201"]["inputs"]["prompt"] = prompt
    workflow["196"]["inputs"]["value"] = int(duration)
    
    # 2. 種子隨機化 (Cache Prevention)
    # LTX 2.3 需要同時更新影像種子(114)與音頻種子(115)
    random_seed = random.randint(0, 10**12) 
    workflow["114"]["inputs"]["noise_seed"] = random_seed
    workflow["115"]["inputs"]["noise_seed"] = random_seed
    print(f"Cache Prevention: Injected random seed {random_seed} into Nodes 114 & 115.")
    
    return workflow

def upload_image(image_path):
    """將圖片上傳至 ComfyUI input 目錄"""
    with open(image_path, "rb") as f:
        files = {"image": f}
        data = {"overwrite": "true"}
        res = requests.post(f"{COMFYUI_API_URL}/upload/image", files=files, data=data)
        res.raise_for_status()
        return res.json()["name"]

def run_workflow(workflow):
    """發送工作流並獲取 prompt_id"""
    payload = {"prompt": workflow}
    res = requests.post(f"{COMFYUI_API_URL}/prompt", json=payload)
    res.raise_for_status()
    return res.json()["prompt_id"]

def wait_for_completion(prompt_id):
    """輪詢直到任務完成"""
    while True:
        res = requests.get(f"{COMFYUI_API_URL}/history/{prompt_id}")
        res.raise_for_status()
        history = res.json()
        if prompt_id in history:
            return history[prompt_id]
        time.sleep(2)

def get_video_download_info(history_node):
    """從歷史記錄中提取視頻下載資訊，增加極強的魯棒性以應對 VHS 節點不穩定的輸出格式"""
    outputs = history_node.get("outputs", {})
    node_203 = outputs.get("203")
    if not node_203:
        raise FileNotFoundError("Could not find output from node 203 (SaveVideo)")
    
    fname = None
    subfolder = ""
    vtype = "output"
    
    # 1. 嘗試從輸出列表中提取 (標準路徑)
    if isinstance(node_203, list):
        for output in node_203:
            if isinstance(output, dict) and "filename" in output:
                fname = output["filename"]
                subfolder = output.get("subfolder", "")
                vtype = output.get("type", "output")
                break
    
    # 2. 嘗試從字典中提取 (某些版本 VHS 直接回傳字典)
    if not fname and isinstance(node_203, dict) and "filename" in node_203:
        fname = node_203["filename"]
        subfolder = node_203.get("subfolder", "")
        vtype = node_203.get("type", "output")
    
    # 3. 深度掃描：尋找任何包含 .mp4 的字串
    if not fname:
        def find_mp4_in_obj(obj):
            if isinstance(obj, str) and obj.endswith('.mp4'): return obj
            if isinstance(obj, dict):
                for v in obj.values():
                    res = find_mp4_in_obj(v)
                    if res: return res
            if isinstance(obj, list):
                for i in obj:
                    res = find_mp4_in_obj(i)
                    if res: return res
            return None
        
        fname = find_mp4_in_obj(node_203)
    
    if not fname:
        raise FileNotFoundError("Video filename not found in Node 203 outputs after deep scan")
        
    return {"filename": fname, "subfolder": subfolder, "type": vtype}

def download_and_save(info, user_id):
    """實作強效重試機制與物理路徑保底，解決 ComfyUI API /view 接口 404 問題"""
    ensure_dir(DELIVERY_DIR)
    
    fname = info["filename"]
    subfolder = info["subfolder"]
    vtype = info["type"]
    
    # 構建候選 API 路徑
    candidates = [
        f"{COMFYUI_API_URL}/view?filename={fname}&subfolder={subfolder}&type={vtype}",
        f"{COMFYUI_API_URL}/view?filename={fname}&subfolder={subfolder}&type=output",
        f"{COMFYUI_API_URL}/view?filename={fname}&subfolder={subfolder}&type=temp",
        f"{COMFYUI_API_URL}/view?filename={fname}",
    ]
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    pid = os.getpid()
    final_name = f"LTX2.3_I2V_{user_id}_{timestamp}_{pid}.mp4"
    final_path = os.path.join(DELIVERY_DIR, final_name)
    
    # --- 第一階段：API 魯棒下載策略 ---
    max_retries = 6
    retry_interval = 5
    pre_heat_sleep = 10
    
    print(f"Pre-heating: Waiting {pre_heat_sleep}s for disk flush...")
    time.sleep(pre_heat_sleep)
    
    api_success = False
    for attempt in range(1, max_retries + 1):
        print(f"Download attempt {attempt}/{max_retries} via API...")
        for url in candidates:
            try:
                res = requests.get(url, stream=True, timeout=10)
                if res.status_code == 200:
                    with open(final_path, 'wb') as f:
                        for chunk in res.iter_content(chunk_size=8192):
                            f.write(chunk)
                    print(f"Successfully saved via API to: {final_path}")
                    return final_path
            except Exception:
                pass
        
        if attempt < max_retries:
            print(f"API attempt {attempt} failed. Retrying in {retry_interval}s...")
            time.sleep(retry_interval)
            
    # --- 第二階段：物理強攻保底 (Physical Fallback) ---
    print("All API attempts failed. Triggering Physical Recovery Mode...")
    try:
        physical_path = os.path.join(PHYSICAL_OUTPUT_DIR, fname)
        if os.path.exists(physical_path):
            print(f"Physical file found at: {physical_path}")
            shutil.copy2(physical_path, final_path)
            print(f"Successfully recovered via physical copy to: {final_path}")
            return final_path
        else:
            print(f"Physical file not found at: {physical_path}")
    except Exception as e:
        print(f"Physical recovery error: {e}")
            
    raise IOError(f"All download and physical recovery attempts failed for filename: {fname}")

def main(workflow_json_path, image_path, prompt, duration, user_id):
    try:
        # 1. 準備
        with open(workflow_json_path, "r", encoding="utf-8") as f:
            workflow = json.load(f)
        
        # 上傳圖片
        uploaded_name = upload_image(image_path)
        workflow = inject_inputs(workflow, uploaded_name, prompt, duration)
        
        # 2. 執行
        print(f"Starting LTX 2.3 I2V generation for user {user_id}... Duration: {duration}s")
        prompt_id = run_workflow(workflow)
        
        # 3. 等待
        history = wait_for_completion(prompt_id)
        
        # 4. 下載與交付
        info = get_video_download_info(history)
        print(f"Video info retrieved: {info}")
        
        final_path = download_and_save(info, user_id)
        print(f"Successfully delivered to: {final_path}")
        
        return final_path
        
    except Exception as e:
        print(f"Error during execution: {e}")
        return None

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 5:
        main(sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
