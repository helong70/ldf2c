# ldf2c

这是一个从 LIN LDF 文件生成 C 语言帧定义和 pack/unpack 实现的小工具（`ldf2c.py`），也可以打包为独立可执行文件 `ldf2c.exe`。

## 功能摘要
- 解析 LDF 中的 `Frames`、`Signals`、`Signal_encoding_types`。
- 生成 `.h`（包含 `FRAME_ID_*`、`FRAME_LEN_*`、encoding enums、frame `typedef struct`）和 `.c`（pack/unpack 实现，使用位操作 helper）。
- 根据信号位宽自动映射为 `uint8_t/uint16_t/uint32_t`。
- 支持通过 `-o/--out` 指定输出基名（含路径）。

## 快速开始
在项目根（包含 `ldf2c.py`）运行：

```powershell
# 使用 Python 源脚本
python ldf2c.py "SDB325100_KO11_OGM_OGM_LIN1_250720 -11.ldf" -o myframes
```

生成文件为 `myframes.h` 和 `myframes.c`（路径由 `-o` 决定）。

如果已用 PyInstaller 打包，使用 exe：

```powershell
# 在 dist 目录或用相对/绝对路径调用
.\dist\ldf2c.exe "SDB325100_KO11_OGM_OGM_LIN1_250720 -11.ldf" -o myframes
# 或当前目录为 dist 时：
.\ldf2c.exe -h
```

> 注意：PowerShell 不会自动在当前目录查找可执行，必须加 `./` 或 `.\` 前缀。

## CLI 选项
- `<ldf>`: 必选，LDF 文件路径。路径有空格时请加引号。
- `-o, --out`: 可选，输出基名（不含扩展名）。如果包含目录，会按照该路径生成；否则在 LDF 同目录生成。

示例：

```powershell
# 输出到指定目录（目录若不存在，请先创建）
.\dist\ldf2c.exe "C:\path\to\input.ldf" -o "C:\output\myframes"
```

## 打包为独立 exe（Windows，PowerShell）
推荐在虚拟环境中打包：

```powershell
# 在项目根
python -m venv .venv
# 激活（PowerShell）
. .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install pyinstaller
# 生成单文件 exe
pyinstaller --onefile --name ldf2c ldf2c.py
# 产物在 dist\ldf2c.exe
```

如果 PowerShell 报 `ldf2c.exe: The term 'ldf2c.exe' is not recognized`，请在命令前加 `./`：

```powershell
.\ldf2c.exe -h
```

## 生成代码说明
- 头文件 `.h` 包含 `#include <stdint.h>`、`#include <stdbool.h>`、`FRAME_ID_*`、`FRAME_LEN_*`、encoding enums 与结构体定义。
- 源文件 `.c` 会生成 `pack_left_shift_*` / `unpack_right_shift_*` 等 helper，并用它们实现 pack/unpack。
- 对于 16-bit 跨字节的 unpack，代码会生成两行风格：

```c
frame->SIG = unpack_right_shift_u8(data[low_index], low_shift, low_mask);
frame->SIG |= unpack_left_shift_u16(data[high_index], high_shift, high_mask);
```

## 常见问题与排查
- LDF 未解析出帧：确认 LDF 中有 `Frames { ... }`，且文件编码为 UTF-8（或转换后再试）。
- 生成的类型不对：工具根据 `Signals` 区块里的位宽决定类型；若 LDF 中缺失 `Signals` 区块，工具会默认使用 8 位。
- 无法运行 exe：在 PowerShell 中必须用 `.ile.exe` 或 `.
elative\file.exe`，或者使用完整路径。

## 下一步与贡献
- 可以添加对 signed/scaling/endianness 的支持、单元测试与 round-trip 验证。
- 欢迎在仓库中提交 issue 或 PR 来改进解析鲁棒性与代码风格。

---

