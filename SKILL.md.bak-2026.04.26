---
name: comfyui_ltx2.3_i2v_nsfw
description: 專業級 LTX 2.3 圖像轉視頻 (I2V) 閉環生成流程。採用雙階段採樣、空間放大與嚴格的資源回收機制，專為 RTX 5090 優化。
---

## 1. 資源定義 (Resource Definition)
- **伺服器地址**: `http://172.16.1.3:8188` (本地 ComfyUI API 終端)
- **工作流藍圖**: `references/LTX2.3-I2V-NSFW-API_2026.04.26.json`
- **執行腳本**: `scripts/run_i2v.py`

## 2. 節點映射表 (Node Mapping)
為了確保 API 注入的精確性，請嚴格遵守以下節點編號映射：

| 節點編號 | 角色 | 功能描述 | 注入類型 |
| :--- | :--- | :--- | :--- |
| **149** | `Load Image` | 來源圖像輸入 | `image` (路徑/名稱) |
| **201** | `CR Prompt Text` | 正向提示詞 (動作/對話) | `prompt` (文本) |
| **196** | `INTConstant` | 總秒數 (Duration) | `value` (整數) |
| **110** | `CLIP Text Encode` | 負向提示詞 (預設) | `text` (文本) |
| **200** | `UNETLoader` | LTX 2.3 主模型 | 資源配置 |
| **202** | `Power Lora Loader` | LoRA 組合權重 | 資源配置 |
| **203** | `Save Video` | 最終視頻輸出 | **路徑捕獲目標** |
| **191** | `PurgeVRAM V2` | 顯存回收 | 資源回收 |

## 3. 觸發條件
- 用戶要求使用 LTX 2.3 進行 I2V 生成。
- 需要高解析度、精確動作控制且內容涉及 NSFW/高強度表現。

## 執行模式 (Execution Mode)
- **必須使用背景非同步執行**。由於視頻生成耗時極長且涉及顯存回收，禁止在前台同步等待，以防止 Agent 超時或阻塞。

## 4. 必需輸入項 (Mandatory)
- `image`: 來源圖像路徑 $\\rightarrow$ 注入節點 **149**。
- `prompt`: 詳細的動作與對話描述 $\\rightarrow$ 注入節點 **201**。
- `duration`: 影片總秒數 (**強制 $\\le 20$ 秒**) $\\rightarrow$ 注入節點 **196**。

## 交付協定：三端協作 (Three-End Collaboration)

為了確保大容量視頻文件能穩定交付且不佔用磁碟空間，本技能採用 Engine $\\rightarrow$ Agent $\\rightarrow$ Gateway 的解耦協作流程：

### 1. Engine（生成端：`run_i2v.py`）
- **職責**：注入參數 $\rightarrow$ 驅動 ComfyUI 生成 $\rightarrow$ **透過 API 魯棒下載** $\rightarrow$ 將成品儲存至 `~/.hermes/hermes-agent/output`。
- **下載機制**：為了應對 ComfyUI 伺服器端可能的磁碟刷新延遲 (Disk Flush Delay) 及路徑映射問題，實作「強效下載協議」：
    - **候選路徑回退 (Candidate Fallback)**：自動嘗試多種 `/view` 接口組合（`type=temp` $\\rightarrow$ `type=output` $\\rightarrow$ 簡化路徑），以適應伺服器端不同的暫存位置。
    - **預熱等待 (Pre-heating)**：任務完成後強制等待 10 秒，確保磁碟緩衝區完全寫入，解決 race condition 導致的 404 錯誤。
    - **漸進式重試 (Progressive Retry)**：若所有路徑均回報 404，每隔 5 秒重新嘗試一次，最多重試 6 次，直到檔案就緒。
- **命名規則**：`LTX2.3_I2V_{user_id}_{timestamp}_{pid}{ext}` (確保多用戶併發時絕對唯一)。
- **輸出**：回傳本地儲存文件的絕對路徑。

### 2. Agent（協調端：Hermes Agent）
- **職責**：獲取路徑 $\\rightarrow$ 執行 **視覺驗證 (Vision Verification)** $\\rightarrow$ 在回覆文字中包含 `MEDIA:{path}` 標記。
- **清理**：在回覆後，**必須使用背景模式 (background=true)** 啟動獨立的清理腳本 `python3 ~/.hermes/skills/mlops/comfyui_ltx2.3_i2v_nsfw/scripts/run_i2v_cleanup.py [path] [delay]`，以防止因延遲等待（預設 180 秒）導致的前台超時中斷，確保在 Gateway 上傳大文件完成後才物理刪除。

### 3. Gateway（發送端：Telegram Gateway）
Gateway 監聽 Agent 的回覆文字，職責：
1. **偵測標記**：偵測回覆文字中是否包含 `MEDIA:{path}` 標記。
2. **讀取檔案**：從伺服器硬碟讀取對應路徑的視頻檔案。
3. **原生發送**：調用 Telegram API 以原生視頻格式（`send_video`）發送給用戶。
4. **清理文字**：從發送給用戶的文字中移除 `MEDIA:` 標記，確保聊天界面簡潔。

## 磁碟衛生 (Disk Hygiene)
本技能遵循「**零留存 (Zero-Retention)**」原則，防止大容量視頻文件佔滿磁碟空間：
- **Agent 協調清理**：成品通過 `MEDIA:` 訊號交付後，由 Agent 啟動獨立清理腳本 `run_i2v_cleanup.py`，確保在 Gateway 上傳完成後物理刪除檔案。
- **單一責任**：Engine 負責生產 $\\rightarrow$ Agent 負責生命週期管理。
- **最高優先級**：由於視頻文件體積大，任何未能觸發清理的檔案都被視為系統漏洞。

---

## 5. 閉環執行協議 (Closed-Loop Protocol)

### 階段 A：執行前預檢 (Pre-flight)
1. **時長判定 (Duration Logic)**：
   - **優先級**：用戶指定 $\\rightarrow$ 語義預設 $\\rightarrow$ 系統保底。
   - **語義預設映射表**：
     | 複雜度 | 典型場景 | 建議秒數 | 理由 |
     | :--- | :--- | :--- | :--- |
     | **低 (Micro)** | 微笑、眨眼、輕微呼吸 | **5s** | 防止簡單動作過長導致僵硬。 |
     | **中 (Standard)** | 說話、親吻、擁抱、簡單移動 | **12s** | LTX 2.3 的甜點區 (Sweet Spot)。 |
     | **高 (Complex)** | 走動、多階段動作 (先...後...) | **18s** | 確保敘事完整，但需警惕時空漂移。 |
   - **強制限制**：無論如何 $\\le 20$s。若超過，必須攔截並要求調低。
   - **告知義務**：Agent 在發起執行前，必須明確告知用戶：「根據動作複雜度，我為您設定時長為 X 秒」。
2. **防止快取 (Cache Prevention)**：
   - **隨機化種子**：為了防止 ComfyUI 因參數相同而直接回傳快取結果，必須在注入參數時隨機化種子。
   - **目標節點**：必須同時隨機化 **Node 114 (影像種子)** 與 **Node 115 (音頻種子)**。
3. **比例對齊**：確認原圖比例。若比例極端，需在心中預演 `ResizeImagesByLongerEdge` (960px) 後的視覺影響。
4. **權重檢查**：確認 Lora 組合權重 (Reasoning 1.0, Puss-Daddy 1.0, Beeg 0.8)。

### 階段 B：肌肉執行 (Execution)
1. **調用腳本**：**必須使用背景模式 (background=true)** 執行 `scripts/run_i2v.py`，傳入 `references/LTX2.3-I2V-NSFW-API_2026.04.26.json` 作為路徑。
2. **路徑捕獲**：監控 API `/history`，精確攔截 **節點 203** 的輸出路徑，並透過強效重試機制確保下載成功。
3. **本地儲存**：將下載的檔案儲存至 `~/.hermes/hermes-agent/output` 並以時間戳命名。

### 階段 C：視覺驗證 (Vision Verification)
- **第一幀檢查**：使用 Vision AI 比對原圖與視頻第一幀，確保特徵未丟失。
- **動作檢查**：抽樣檢查視頻中段，確認無明顯的「時空漂移」或背景液化。
- **成品評估**：若發現肢體畸形或雜色，記錄故障點。

### 階段 D：資源回收 (Hygiene) - **最高優先級**
1. **暫存清理**：確認 `ComfyUI/temp` 中相關臨時文件已被 `run_i2v.py` 清理。
2. **顯存釋放**：確保工作流末端的 **節點 191** 已觸發，將 VRAM 歸還給系統。
3. **交付後銷毀 (Post-Delivery Cleanup)**：**在成品通過 Telegram 傳送給使用者後，必須立即刪除 `~/.hermes/hermes-agent/output` 中的對應檔案。禁止在本地留存成品。**

## 執行指令範例
```bash
# 格式: python3 [腳本路徑] [工作流路徑] [來源圖像路徑] "[提示詞]" [秒數]
python3 ~/.hermes/skills/mlops/comfyui_ltx2.3_i2v_nsfw/scripts/run_i2v.py \
~/.hermes/skills/mlops/comfyui_ltx2.3_i2v_nsfw/references/LTX2.3-I2V-NSFW-API_2026.04.26.json \
/path/to/input/image.jpg \
"A cinematic close-up of a woman smiling, soft lighting, 4k" \
12
```

## 6. 故障恢復路徑 (Failure Recovery)
| 現象 | 原因 | 解決方案 |
| :--- | :--- | :--- |
| **API 持續 404 (即便重試)** | ComfyUI `/view` 接口對 LTX 影片檔名路徑映射崩潰 | **執行「物理強攻」**：繞過 API，直接從 `/mnt/c/AI/ComfyUIv0310/output/LTX2.3/` 物理複製檔案至本地 $\rightarrow$ 交付。 |
| **OOM (顯存溢出)** | 幀數過高/解析度過大 | 1. 降低 `duration` $\rightarrow$ 2. 檢查 `VAEDecodeTiled` 是否開啟 |
| **畫面雜色/崩壞** | LoRA 權重過高 | 將 `Beeg Breasts` 權重從 0.8 $\rightarrow$ 0.6 |
| **動作僵硬/不動** | Reasoning LoRA 失效 | 檢查 `LTX2.3_reasoning_I2V_V3` 權重是否為 1.0 |
| **後半段背景流動** | 超出時間窗 | 強制將 `duration` 降低至 12-15 秒 |

## 7. 驗證標準與交付
- **交付物**：原生 Telegram 視頻文件 (MP4)。
- **交付要求**：標記 `@Smart Cheng` $\rightarrow$ 附帶原 Prompt $\rightarrow$ 確認 Vision 驗證通過。
- **最終狀態**：所有臨時路徑清理完畢 $\rightarrow$ 成品傳送後已被刪除 $\rightarrow$ 本地空間恢復原狀。
