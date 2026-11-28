@echo off
rem Unpacks the newest basira_*.zip from your Downloads folder into this project.
rem Usage: download the zip from the chat, then run:  update
set "SRC=%USERPROFILE%\Downloads"
for /f "delims=" %%f in ('dir /b /o-d "%SRC%\basira_*.zip" 2^>nul') do (
    tar -xf "%SRC%\%%f"
    echo Updated from %%f
    goto :eof
)
echo No basira_*.zip found in %SRC%. Download it from the chat first.
