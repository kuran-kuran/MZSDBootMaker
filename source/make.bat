Z80AS -x -l -mBOOT-MZ80B BOOT-MZ80B.asm
Z80AS -x -l -mBOOT-MZ2000-2200 BOOT-MZ2000-2200.asm
python -m PyInstaller --noconfirm --onefile --windowed --name MZSDBootMaker MZSDBootMaker.py
