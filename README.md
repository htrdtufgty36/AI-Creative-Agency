# AI Creative Agency — P03.7 / P03.8 部署候選版

面向活動、品牌與跨媒介企劃的五角色 AI 協作系統。Groq API 驅動角色分工，Python 執行共享狀態、流程控制、決策保護及財務驗證。

## 使用方式（Windows）

解壓縮到新資料夾，進入含 app.py 的 AI_Creative_Agency 資料夾。在檔案總管路徑欄輸入 cmd，執行 python -m streamlit run app.py。
若先前未安裝套件，才需執行 python -m pip install -r requirements.txt。
瀏覽器開啟 http://localhost:8501。側欄輸入自己的 Groq 金鑰，或於本機 .streamlit/secrets.toml 設定 Groq = "你的金鑰"。勿提交金鑰。

## 六步工作流程

1. 需求訪談：儲存想法、請 AI 分析，補充後可再次分析。
2. 條件確認：中文表單確認 Brief、預算及已知條件。
3. 策略與創意：依序生成策略、適用的 Brand Bible、Creative Bible 與創意。創意決策可提供回饋、自訂、暫緩及確認。每個生成成果會提示下一模組。
4. 執行與預算：檢視執行規劃、Python 核算成本、差額與假設。
5. 品質審查：分級問題、局部修正（兩次成功修正上限）、更新受影響模組後重新審查。
6. 成果輸出：HTML、Markdown 與 JSON，未通過審查仍可匯出草案；無重大問題才可人工正式結案。

右側已知條件預設唯讀，點「調整條件」後編輯、確認。由確定性 Controller 比較差異、更新共享狀態、記錄受影響模組；生成更新需由使用者觸發。歷史敘述可能保留舊條件，最新結構化條件優先。預算、人數等欄位依企劃類型呈現。純預算變更至少影響執行、財務與審查，若上游內容明確引用原金額，也標記相關上游和依賴模組需更新。未確認資訊不要當作事實。

新版決策撤銷僅在決策後沒有新模組版本的情況下可安全恢復狀態；若已生成新版本，需使用備份或另行修改。早期 Checkpoint 無撤銷紀錄。混合與自動提交模式只影響確認／提交，尚無全自動排程。生成候選方案會拒絕字面重複，尚無完整語意相似度檢測。

## 續跑舊版

側欄「專案備份與還原」匯入 P03.5/P03.6 的 Checkpoint。先保留原始備份；模型歷史與版本保留。舊版人數、日期等從使用者原始輸入的明確格式擷取，其他若未知需人工補充，不自動捏造。不要把私人 Checkpoint 上傳到公開 Repo。

## 部署準備

把本資料夾中的原始碼、requirements.txt、.streamlit/config.toml、.gitignore 與 README.md 上傳至 GitHub repo（勿上傳 ZIP 本身、金鑰或私人企劃）。
使用支援 Streamlit 的 Python 網頁部署服務，主程式選 app.py。若使用 Streamlit Community Cloud，可從 GitHub 選 repo/branch/entrypoint；需共用服務端金鑰時在私有 secrets 設定。建議展示版由操作人員輸入自己的 key，避免公開消耗開發者 API 額度。部署服務的實際介面與政策以當時官方指引為準。
目前未部署公開網址。

## 驗證

python -m unittest discover -v：28 項零 API 測試通過，包括版本、共享條件、權限、舊版還原、品質、財務和撤銷保護。已用先前 CaratLab Checkpoint 驗證恢復舊資料的條件欄位。Python 語法通過。開發執行環境未安裝 Streamlit，正式版 UI 實際渲染與 API 呼叫仍待本機驗收。

圖片模組目前保留 image_prompt，尚未串接圖片生成 API；此為已知限制。機制是多角色 LLM 呼叫加 Python 控制器，非獨立自主排程代理群。所有成本與法務事項需要人工確認，未完成審查的輸出屬草案。
