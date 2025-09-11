import re
import os

class LDFParser:
    def get_signal_widths(self):
        # 解析 Signals 区块，返回信号名到位宽的映射
        with open(self.ldf_path, 'r', encoding='utf-8') as f:
            content = f.read()
        signals_block = re.search(r'Signals\s*{([\s\S]*?)}', content)
        signal_widths = {}
        if signals_block:
            signals_text = signals_block.group(1)
            # 全区块正则扫描，支持任意格式
            for m in re.finditer(r'(\w+)\s*:\s*(\d+)', signals_text):
                sig_name, width = m.groups()
                signal_widths[sig_name.strip().lower()] = int(width)
        return signal_widths

    def get_signal_encodings(self):
        # 解析 Signal_encoding_types 区块，返回 encoding name -> list of (symbol, value)
        with open(self.ldf_path, 'r', encoding='utf-8') as f:
            content = f.read()
        encodings = {}
        start = content.find('Signal_encoding_types')
        if start == -1:
            return encodings
        # 找到第一个 '{' 并解析内部
        brace_idx = content.find('{', start)
        if brace_idx == -1:
            return encodings
        i = brace_idx + 1
        while i < len(content):
            # 跳过空白和注释可能的分隔
            while i < len(content) and content[i].isspace():
                i += 1
            name_m = re.match(r"(\w+)", content[i:])
            if not name_m:
                break
            enc_name = name_m.group(1)
            i += len(enc_name)
            # 跳到 '{'
            while i < len(content) and content[i] != '{':
                i += 1
            if i >= len(content):
                break
            i += 1
            brace_count = 1
            enc_body = ''
            while i < len(content) and brace_count > 0:
                if content[i] == '{':
                    brace_count += 1
                elif content[i] == '}':
                    brace_count -= 1
                    if brace_count == 0:
                        i += 1
                        break
                if brace_count > 0:
                    enc_body += content[i]
                i += 1
            members = []
            for lm in re.finditer(r'logical_value\s*,\s*(\d+)\s*,\s*"([^\"]+)"', enc_body):
                val = int(lm.group(1))
                label = lm.group(2).strip()
                members.append((label, val))
            if members:
                encodings[enc_name] = members
        return encodings
        return encodings
    def __init__(self, ldf_path):
        self.ldf_path = ldf_path
        self.frames = []
        self.parse()

    def parse(self):
        print('开始解析 LDF 文件:', self.ldf_path)
        with open(self.ldf_path, 'r', encoding='utf-8') as f:
            content = f.read()
        print('文件内容前200字符:', content[:200])
        frames_start = content.find('Frames {')
        if frames_start == -1:
            print('未找到 Frames 区块')
            return
        print('Frames 区块起始索引:', frames_start)
        # 修复括号配对逻辑，逐字符计数
        i = frames_start + len('Frames {')
        brace_count = 1
        frames_text = ''
        while i < len(content):
            if content[i] == '{':
                brace_count += 1
            elif content[i] == '}':
                brace_count -= 1
                if brace_count == 0:
                    break
            frames_text += content[i]
            i += 1
        if not frames_text:
            print('Frames 区块提取失败')
            return
        print('Frames 区块内容前200字符:', frames_text[:200])
        frame_pattern = re.compile(r'(\w+):\s*(0x[0-9A-Fa-f]+|\d+),\s*\w+,\s*(\d+)\s*{([^}]*)}', re.MULTILINE)
        signal_pattern = re.compile(r'(\w+),\s*(\d+)\s*;')
        frame_count = 0
        for match in frame_pattern.finditer(frames_text):
            name, fid, dlc, signals = match.groups()
            sigs = []
            for s in signal_pattern.finditer(signals):
                sig_name, bit_offset = s.groups()
                sigs.append({'name': sig_name, 'bit_offset': int(bit_offset)})
            self.frames.append({
                'name': name,
                'id': int(fid, 0),
                'dlc': int(dlc),
                'signals': sigs
            })
            frame_count += 1
        print(f'解析到 {frame_count} 个帧')

    def get_frames(self):
        return self.frames

# 生成 .h 文件
def generate_h(frames, out_path, ldf_path):
    # 使用传入的 ldf_path 解析信号宽度
    parser = LDFParser(ldf_path)
    signal_widths = parser.get_signal_widths()
    encodings = parser.get_signal_encodings()
    def get_type(width):
        if width <= 8:
            return 'uint8_t'
        elif width <= 16:
            return 'uint16_t'
        elif width <= 32:
            return 'uint32_t'
        else:
            return 'uint8_t /* custom width */'
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('// Auto-generated from LDF\n')
        f.write('#ifndef LDF_FRAMES_H\n#define LDF_FRAMES_H\n\n')
        f.write('#include <stdint.h>\n')
        f.write('#include <stdbool.h>\n\n')
        # 宏定义
        for frame in frames:
            f.write(f'#define FRAME_ID_{frame["name"].upper()} {frame["id"]}\n')
        for frame in frames:
            f.write(f'#define FRAME_LEN_{frame["name"].upper()} {frame["dlc"]}\n')
        f.write('\n')
        # 输出 encoding enums（先于结构体）
        for enc_name, members in encodings.items():
            enum_name = enc_name.upper()
            f.write(f'typedef enum {{\n')
            for label, val in members:
                # 转成合法的枚举标识符
                ident = re.sub(r'[^0-9A-Za-z_]', '_', label).upper()
                f.write(f'    {enum_name}_{ident} = {val},\n')
            f.write(f'}} {enc_name}_t;\n\n')
        # 结构体定义
        for frame in frames:
            f.write(f'typedef struct {{\n')
            for sig in frame['signals']:
                width = signal_widths.get(sig['name'].strip().lower(), 8)
                f.write(f'    {get_type(width)} {sig["name"]}; // bit offset: {sig["bit_offset"]}, width: {width}\n')
            f.write(f'}} {frame["name"]}_t;\n\n')
        # 声明 pack/unpack 原型
        for frame in frames:
            f.write(f'void unpack_{frame["name"]}({frame["name"]}_t* frame, const uint8_t* data);\n')
            f.write(f'void pack_{frame["name"]}(const {frame["name"]}_t* frame, uint8_t* data);\n')
        f.write('\n')
        f.write('#endif // LDF_FRAMES_H\n')

# 生成 .c 文件

def generate_c(frames, out_path, ldf_path):
    # 从 LDF 中获取信号位宽信息
    parser = LDFParser(ldf_path)
    signal_widths = parser.get_signal_widths()
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('// Auto-generated from LDF\n')
        # include the header that matches the output basename
        header_name = os.path.splitext(os.path.basename(out_path))[0] + '.h'
        f.write(f'#include "{header_name}"\n')
        f.write('#include <string.h>\n')
        f.write('#include <stdint.h>\n\n')
        # 写入 helper 函数（基于用户提供的 pack/unpack helper，但使用 stdint 类型）
        f.write('static uint8_t pack_left_shift_u8(uint8_t value, uint8_t shift, uint8_t mask) {\n')
        f.write('    return (uint8_t)((uint8_t)(value << shift) & mask);\n')
        f.write('}\n\n')
        f.write('static uint8_t pack_left_shift_u16(uint16_t value, uint8_t shift, uint8_t mask) {\n')
        f.write('    return (uint8_t)((uint8_t)(value << shift) & mask);\n')
        f.write('}\n\n')
        f.write('static uint8_t pack_right_shift_u16(uint16_t value, uint8_t shift, uint8_t mask) {\n')
        f.write('    return (uint8_t)((uint8_t)(value >> shift) & mask);\n')
        f.write('}\n\n')
        f.write('static uint16_t unpack_left_shift_u16(uint8_t value, uint8_t shift, uint8_t mask) {\n')
        f.write('    return (uint16_t)((uint16_t)(value & mask) << shift);\n')
        f.write('}\n\n')
        f.write('static uint8_t unpack_right_shift_u8(uint8_t value, uint8_t shift, uint8_t mask) {\n')
        f.write('    return (uint8_t)((uint8_t)(value & mask) >> shift);\n')
        f.write('}\n\n')
        f.write('static uint16_t unpack_right_shift_u16(uint8_t value, uint8_t shift, uint8_t mask) {\n')
        f.write('    return (uint16_t)((uint16_t)(value & mask) >> shift);\n')
        f.write('}\n\n')

        for frame in frames:
            # 解包函数
            f.write(f'void unpack_{frame["name"]}({frame["name"]}_t* frame, const uint8_t* data) {{\n')
            f.write('    if (!frame || !data) return;\n')
            for sig in frame['signals']:
                name = sig['name']
                bitoff = int(sig['bit_offset'])
                width = int(signal_widths.get(name.strip().lower(), 8))
                start_byte = bitoff // 8
                start_bit = bitoff % 8
                bits_in_first = min(8 - start_bit, width)
                f.write(f'    // {name}: bit offset {bitoff}, width {width}\n')
                if width <= 8:
                    mask = ((1 << width) - 1) << start_bit
                    f.write(f'    frame->{name} = unpack_right_shift_u8(data[{start_byte}], {start_bit}, 0x{mask:02X});\n')
                elif width <= 16:
                    remaining = width - bits_in_first
                    mask_low = ((1 << bits_in_first) - 1) << start_bit
                    mask_high = (1 << remaining) - 1
                    # 低位来自 start_byte， 高位来自 start_byte+1
                    f.write(f'    frame->{name} = unpack_right_shift_u8(data[{start_byte}], {start_bit}, 0x{mask_low:02X});\n')
                    f.write(f'    frame->{name} |= unpack_left_shift_u16(data[{start_byte + 1}], {bits_in_first}, 0x{mask_high:02X});\n')
                else:
                    # 回退到逐位提取（保守）
                    f.write(f'    // width >16, fallback to bit-by-bit extraction\n')
                    f.write(f'    uint32_t tmp_{name} = 0;\n')
                    f.write(f'    for (int i=0;i<{width};++i) tmp_{name} |= ((uint32_t)((data[({start_byte}*8 + {start_bit}) + i)/8] >> ((({start_bit}) + i)%8)) & 1u) << i;\n')
                    f.write(f'    frame->{name} = tmp_{name};\n')
                
            f.write('}\n\n')
            # 封包函数
            f.write(f'void pack_{frame["name"]}(const {frame["name"]}_t* frame, uint8_t* data) {{\n')
            f.write('    if (!frame || !data) return;\n')
            f.write('    memset(data, 0, %d);\n' % frame['dlc'])
            for sig in frame['signals']:
                name = sig['name']
                bitoff = int(sig['bit_offset'])
                width = int(signal_widths.get(name.strip().lower(), 8))
                start_byte = bitoff // 8
                start_bit = bitoff % 8
                bits_in_first = min(8 - start_bit, width)
                f.write(f'    // {name}: bit offset {bitoff}, width {width}\n')
                if width <= 8:
                    mask = ((1 << width) - 1) << start_bit
                    f.write(f'    data[{start_byte}] |= pack_left_shift_u8((uint8_t)frame->{name}, {start_bit}, 0x{mask:02X});\n')
                elif width <= 16:
                    remaining = width - bits_in_first
                    mask_low = ((1 << bits_in_first) - 1) << start_bit
                    mask_high = (1 << remaining) - 1
                    f.write(f'    data[{start_byte}] |= pack_left_shift_u16((uint16_t)frame->{name}, {start_bit}, 0x{mask_low:02X});\n')
                    f.write(f'    data[{start_byte + 1}] |= pack_right_shift_u16((uint16_t)frame->{name}, {bits_in_first}, 0x{mask_high:02X});\n')
                else:
                    # 回退到逐位写入（保守）
                    f.write(f'    // width >16, fallback to bit-by-bit insertion\n')
                    f.write(f'    for (int i=0;i<{width};++i) {{\n')
                    f.write(f'        int b = {bitoff} + i;\n')
                    f.write(f'        if (((frame->{name} >> i) & 1u)) data[b/8] |= (1u << (b%8)); else data[b/8] &= (uint8_t)~(1u << (b%8));\n')
                    f.write('    }\n')
            f.write('}\n\n')
    # Note: removed duplicate 32-bit-window based generation. The generator now
    # emits only helper-based pack/unpack functions above (pack_left_shift_*/unpack_*).

def main():
    import argparse
    import os
    ap = argparse.ArgumentParser(description='Generate .h and .c from LDF')
    ap.add_argument('ldf', help='Path to the .ldf file')
    ap.add_argument('-o', '--out', help='Output base name (no extension). If a path is given it will be used as full path without extension. If omitted, generates ldf_frames.h/.c next to the LDF.', default=None)
    args = ap.parse_args()
    ldf_path = args.ldf
    if not os.path.isfile(ldf_path):
        print('找不到指定的 LDF 文件:', ldf_path)
        return
    parser = LDFParser(ldf_path)
    frames = parser.get_frames()
    if not frames:
        print('未解析到任何帧，请检查 LDF 文件格式或解析逻辑！')
        return
    # 决定输出基名
    if args.out:
        out_arg = args.out
        out_noext = os.path.splitext(out_arg)[0]
        # 如果提供了目录部分，尊重它；否则放在 ldf 同目录下
        out_dir = os.path.dirname(out_noext)
        if out_dir:
            out_base = out_noext
        else:
            out_base = os.path.join(os.path.dirname(ldf_path), out_noext)
    else:
        out_base = os.path.join(os.path.dirname(ldf_path), 'ldf_frames')
    h_path = out_base + '.h'
    c_path = out_base + '.c'
    generate_h(frames, h_path, ldf_path)
    generate_c(frames, c_path, ldf_path)
    print(f'已生成: {h_path}, {c_path}')

if __name__ == '__main__':
    main()
