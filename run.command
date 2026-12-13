#!/bin/zsh
cd -- "${0:A:h}"
if command -v python3 >/dev/null 2>&1; then
  python3 app.py --open
else
  print 'Нужен Python 3.10 или новее. Инструкция — README.txt.'
fi
read '?Нажмите Enter, чтобы закрыть окно.'
