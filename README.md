# ImgPolisher
画像を素早く整えます


## 起動時の注意

**macOS**

対象のディレクトリで以下を実行する

```
xattr -dr com.apple.quarantine ImgPolisher.app
```

## ビルド方法

### macOS

```
pip3 install pyside6 pillow pyinstaller

cd ImgPolisher

pyinstaller \
  --noconfirm \
  --clean \
  --distpath dist/macos \
  --workpath build \
  ImgPolisher.spec
```

### Windows

```
python -m pip install pyside6 pillow pyinstaller

cd ImgPolisher

pyinstaller ^
  --noconfirm ^
  --clean ^
  --windowed ^
  --name ImageTool ^
  --icon src\assets\ico_win.ico ^
  --distpath dist/windows ^
  --workpath build ^
  src/main.py
```