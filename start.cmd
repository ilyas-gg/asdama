@echo off
cd /d "%~dp0"
if exist "..\work\env\Scripts\python.exe" (
  "..\work\env\Scripts\python.exe" -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
) else (
  py -3.12 -m streamlit run app.py --server.address 127.0.0.1 --browser.gatherUsageStats false
)

