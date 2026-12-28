@echo off
chcp 65001 >nul
cd /d "C:\crm_vagas"
"C:\Users\Cicero\AppData\Local\Python\pythoncore-3.15-64\python.exe" -m streamlit run app_crm.py
