"""MZSDBootMaker: self-contained GUI and embedded, assembled SD boot loaders."""
from __future__ import annotations
import base64
import gzip
import io
import os
from pathlib import Path
import re
import shutil
import struct
import sys
import tempfile
import unicodedata
import zlib
from collections import deque
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

ASSETS = {'80B': ('AVVZMUJPT1QNICAgICAgICAgNAOgEqASAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADz2+jmH/aA0+ghJRURANQBrwDtsNvo5j/T6CHIEhEA8AEMA+2wwwDwMfD/PorTo6/ToNOiPpPNrPDNoPAh8fAGIX7NrPAjEPnNoPDNoPAhEvEBgADN0PB3Iwt4sSD2zaDwKiTxfP7wODYgBH23KDAqJvF8tSApKijxfLUgIgEA8CEAAM188CEAwBGS8QFLAO2wIRLyEQDAAUsA7bDDAMA+/sOo8D6UzazwzaDwzaDwzaDwec2s8HjNrPDN0PB3Iwt4sSD2zaDwyc3Q8LfIw6jw83YY/PUPDw8P5g/Nv/Dx9eYPzb/w8cnToD4F06PN4/A+BNOjzerwyc3j8Nuh9T4F06PN6vA+BNOj8cnbouaAKPrJ26LmgCD6yVVZMS5tenQNDQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAqJPF85g9nOirxX9vo5h/2gNPoezL/1yKt1AGS8SEA1xZL2+jmP9PoCl/b6OYf9oDT6HMDIxUg6sMA1NVX2+hf5j/T6Hp3e9Po0ckx/tftS63UIQDwzTbUKq3UfP4PIA59/v8gCTr/1yH//807wCEA1xEAwAFLAO2w2+LLz9PiGP4+lM1o1M1c1M1c1M1c1HnNaNR4zWjUzYzUzTvAIwt4sSD0zVzUyc2M1LfIw2TU83YY/PUPDw8P5g/Ne9Tx9eYPzXvU8cnToD4F06PNn9Q+BNOjzabUyc2f1Nuh9T4F06PNptQ+BNOj8cnbouaAKPrJ26LmgCD6yQAA', 409), '2000': ('AUpJS0VOQk9PVA0gICAgICAgUgKgEqASAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADz2+jmH/bA0+ghVRQRANQBnQDtsNvo5j/T6CHIEhEA8AEqAu2wwwDwMfD/PorTo6/ToNOiPpPNp/DNm/Ah7PAGIX7Np/AjEPnNm/DNm/AhDfEBgADNy/B3Iwt4sSD2zZvwKh/xfP7wODEgBH23KCsqIfF8tSAkAQDwIQAAzXfw2+jmH/bA0+g6JfEy/9cqH/F85g9nIpvUwwDUPv7Do/A+lM2n8M2b8M2b8M2b8HnNp/B4zafwzcvwdyMLeLEg9s2b8MnNy/C3yMOj8PN2GPz1Dw8PD+YPzbrw8fXmD8268PHJ06A+BdOjzd7wPgTTo83l8MnN3vDbofU+BdOjzeXwPgTTo/HJ26LmgCj6ydui5oAg+slKSUtFTi5tenQNDQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQ0NDQ0AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAADH+1+1Lm9QhAPDNJtQqm9R8/g8gC33+/yAGOv/XMv//PgPT4xj+PpTNVtTNStTNStTNStR5zVbUeM1W1M161HcjC3ixIPbNStTJzXrUt8jDUtTzdhj89Q8PDw/mD81p1PH15g/NadTxydOgPgXTo82N1D4E06PNlNTJzY3U26H1PgXTo82U1D4E06Pxydui5oAo+snbouaAIPrJAAA=', 404)}


VERSION = "1.00"


class InputError(ValueError):
    pass


class WindowsFileDrop:
    """Receive Explorer drops through WM_DROPFILES; no external Tk extension."""
    def __init__(self, root, receive):
        import ctypes
        from ctypes import wintypes
        self.root = root
        self.receive = receive
        self.pending = deque()
        self.poll_id = None
        self.user = ctypes.WinDLL('user32', use_last_error=True)
        self.shell = ctypes.WinDLL('shell32', use_last_error=True)
        self.user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        self.user.GetAncestor.restype = wintypes.HWND
        root.update_idletasks()
        self.hwnd = self.user.GetAncestor(root.winfo_id(), 2) or root.winfo_id()
        self.set_proc = getattr(self.user, 'SetWindowLongPtrW' if ctypes.sizeof(ctypes.c_void_p) == 8 else 'SetWindowLongW')
        self.set_proc.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        self.set_proc.restype = ctypes.c_void_p
        self.user.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
        self.user.CallWindowProcW.restype = ctypes.c_ssize_t
        self.shell.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        self.shell.DragAcceptFiles.restype = None
        self.shell.DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
        self.shell.DragQueryFileW.restype = wintypes.UINT
        self.shell.DragFinish.argtypes = [wintypes.HANDLE]
        self.shell.DragFinish.restype = None
        proc_type = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t)

        def window_proc(hwnd, message, wparam, lparam):
            if message == 0x0233:  # WM_DROPFILES
                try:
                    count = self.shell.DragQueryFileW(wparam, 0xffffffff, None, 0)
                    paths = []
                    for i in range(count):
                        length = self.shell.DragQueryFileW(wparam, i, None, 0)
                        buf = ctypes.create_unicode_buffer(length + 1)
                        self.shell.DragQueryFileW(wparam, i, buf, length + 1)
                        paths.append(buf.value)
                    # WNDPROC is entered while Tcl services native events.
                    # Never call Tk/Tcl here (including after/after_idle).
                    self.pending.append(paths)
                finally:
                    self.shell.DragFinish(wparam)
                return 0
            return self.user.CallWindowProcW(self.previous, hwnd, message, wparam, lparam)

        self.callback = proc_type(window_proc)
        ctypes.set_last_error(0)
        self.previous = self.set_proc(self.hwnd, -4, ctypes.cast(self.callback, ctypes.c_void_p))
        if not self.previous:
            raise ctypes.WinError(ctypes.get_last_error())
        self.shell.DragAcceptFiles(self.hwnd, True)
        root.bind('<Destroy>', self.on_destroy, add='+')
        self.poll_id = root.after(50, self.poll)

    def poll(self):
        self.poll_id = None
        try:
            while self.pending:
                self.receive(self.pending.popleft())
        finally:
            if self.previous:
                self.poll_id = self.root.after(50, self.poll)

    def post_test_drop(self, path):
        """Exercise the native queued event path for packaged --self-test."""
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        kernel.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel.GlobalLock.restype = ctypes.c_void_p
        kernel.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        kernel.GlobalFree.argtypes = [wintypes.HGLOBAL]
        kernel.GlobalFree.restype = wintypes.HGLOBAL
        post = self.user.PostMessageW
        post.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
        post.restype = wintypes.BOOL
        payload = struct.pack('<IiiII', 20, 0, 0, 0, 1) + (str(path) + '\0\0').encode('utf-16-le')
        handle = kernel.GlobalAlloc(0x42, len(payload))
        if not handle:
            raise ctypes.WinError(ctypes.get_last_error())
        address = kernel.GlobalLock(handle)
        if not address:
            kernel.GlobalFree(handle)
            raise ctypes.WinError(ctypes.get_last_error())
        ctypes.memmove(address, payload, len(payload))
        kernel.GlobalUnlock(handle)
        if not post(self.hwnd, 0x0233, handle, 0):
            kernel.GlobalFree(handle)
            raise ctypes.WinError(ctypes.get_last_error())

    def on_destroy(self, event):
        if event.widget is self.root and self.previous:
            if self.poll_id is not None:
                self.root.after_cancel(self.poll_id)
                self.poll_id = None
            self.shell.DragAcceptFiles(self.hwnd, False)
            self.set_proc(self.hwnd, -4, self.previous)
            self.previous = None


BASIC_BUFFERS = {'SB-5520': 0x4A0D, 'MZ-1Z001': 0x4D0D, 'MZ-1Z002': 0x5E0D}


def patch_basic_buffer(ram, kind, text):
    """Patch RAM by CPU address, never by MZT file offset. Append one CR."""
    if kind not in BASIC_BUFFERS:
        raise InputError('BASICの種類を選択してください。')
    if not text:
        raise InputError('BASICへ入力する文字列を入力してください。')
    if any(not 0x20 <= ord(c) <= 0x7e for c in text):
        raise InputError('BASIC文字入力には半角英数字・記号を使用してください。改行は末尾へ自動追加します。')
    data = text.encode('ascii') + b'\r'
    address = BASIC_BUFFERS[kind]
    if address + len(data) > len(ram):
        raise InputError('入力文字列がメモリ範囲を超えます。')
    result = bytearray(ram)
    result[address:address + len(data)] = data
    return bytes(result)


def mzt_header(name, size, load=0, entry=0, last=0):
    h = bytearray(128)
    h[0] = 1
    h[1:18] = name.encode('ascii')[:16].ljust(17, b'\r')
    struct.pack_into('<HHH', h, 18, size, load, entry)
    h[24] = last
    return h


def parse_mzt(data):
    if len(data) < 128:
        raise InputError('MZTヘッダ（128バイト）がありません。')
    if data[0] != 1:
        raise InputError('マシン語MZT（属性01H）に対応しています。')
    size, load, entry = struct.unpack_from('<HHH', data, 18)
    if size == 0 or len(data) != 128 + size:
        raise InputError(f'MZTのサイズが一致しません。ヘッダ指定 {size:,}、実データ {len(data)-128:,} バイト。')
    if load + size > 65536:
        raise InputError('ロード先＋データサイズが64KBを超えています。')
    return size, load, entry


def machine_hint(ram):
    # Positive textual signatures only; absence does not prove the other model.
    head = ram[:0x1300]
    if b'MZ-80 B' in head or b'TS-1000' in head or b'SB-1520' in head:
        return '80B'
    if b'TS-2000' in head or b'1Z-001' in head or b'1Z001' in head:
        return '2000'
    return None


MAX_STA_BYTES = 256 * 1024 * 1024


def sta_ram_signature(ram):
    """Extra layout evidence before accepting an unknown MEMORY revision."""
    if len(ram) != 65536 or ram[0] != 0xC3:
        return False
    return (b'TS-1000' in ram[0xCF:0xF0] or
            ram[0x655:0x655+21] == b'** MONITOR SB-1520 **' or
            ram[0x1093:0x1093+23] == b'** MONITOR MZ-1Z001M **')


def read_sta(data):
    compressed = data.startswith(b'\x1f\x8b')
    try:
        if compressed:
            with gzip.GzipFile(fileobj=io.BytesIO(data)) as f:
                decoded = f.read(MAX_STA_BYTES + 1)
        else:
            decoded = data
    except (OSError, EOFError, zlib.error) as e:
        raise InputError('STAのgzipデータを展開できません。ファイルの破損・途中切れを確認してください。') from e
    if len(decoded) > MAX_STA_BYTES:
        raise InputError('STAの展開サイズが256MiBを超えています。形式の追加確認が必要です。')
    if len(decoded) < 8:
        raise InputError('STAのヘッダが不足しています。')
    state_version, header_value = struct.unpack_from('<II', decoded)
    if not 1 <= state_version <= 64 or not 1 <= header_value <= 65535:
        raise InputError('STAの保存形式ヘッダを確認できません。')

    # Serialized device label: length (4), "MEMORY" (6), revision (4),
    # device ID (4), then 64KB RAM in the confirmed v3/v4 memory layouts.
    marker = b'\x06\x00\x00\x00MEMORY'
    candidates, revisions = [], set()
    for match in re.finditer(re.escape(marker), decoded):
        metadata = match.end()
        if metadata + 8 > len(decoded):
            continue
        memory_version, device_id = struct.unpack_from('<II', decoded, metadata)
        if not 1 <= memory_version <= 255 or device_id > 65535:
            continue
        revisions.add(memory_version)
        offset = metadata + 8
        ram = decoded[offset:offset+65536]
        if len(ram) != 65536:
            continue
        known = memory_version in (3, 4)
        if known or sta_ram_signature(ram):
            candidates.append((offset, ram, memory_version, known))
    if not candidates:
        versions = ', '.join(str(v) for v in sorted(revisions)) or '不明'
        raise InputError(f'64KB RAMの保存位置を安全に特定できません。MEMORY形式: {versions}。この形式の追加解析が必要です。')
    if len(candidates) != 1:
        raise InputError('RAM領域の候補が複数あり、自動判定できません。誤抽出を避けるため作成を停止しました。')
    offset, ram, memory_version, known = candidates[0]
    hint = machine_hint(ram)
    if hint is None:
        # Preserve model identification for the previously confirmed profiles.
        hint = {35_897_572: '80B', 35_899_596: '80B', 36_045_595: '2000'}.get(len(decoded))
    confidence = '確認済みのRAM形式' if known else 'モニタのコード配置から推定・機種を確認してください'
    if hint is None:
        confidence += ' / 機種はラジオボタンで指定してください'
    return dict(kind='state', ram=ram, hint=hint,
                state_version=state_version, memory_version=memory_version,
                ram_offset=offset, inferred=not known,
                detail=f'STA版{state_version} / MEMORY版{memory_version}: RAM位置 {offset:08X}H / {confidence}')


def inspect_source(path):
    path = Path(path)
    data = path.read_bytes()
    ext = path.suffix.lower()
    if ext == '.mzt':
        size, load, entry = parse_mzt(data)
        return dict(kind='mzt', data=data, hint=machine_hint(data[128:]),
                    detail=f'MZT: {load:04X}H～{load+size-1:04X}H / 実行 {entry:04X}H')
    if ext == '.mze':
        if len(data) != 143376 or data[:8] != b'EMUZ\x01\x00\x02\x00':
            raise InputError('未確認のMZE形式です。対応する形式は143,376バイト、EMUZ 01 00 02 00です。')
        ram = data[0x1000:0x11000]
        return dict(kind='state', ram=ram, hint=machine_hint(ram),
                    detail='MZE: RAM位置 001000H / 判別できない機種はラジオボタンで指定')
    if re.fullmatch(r'\.sta\d+', ext):
        return read_sta(data)
    raise InputError('mze、sta番号、mztのいずれかを選択してください。')


def valid_name(name, limit):
    name = name.strip()
    if not re.fullmatch(r'[A-Za-z0-9-]+', name) or len(name) > limit:
        raise InputError(f'名前は英数字・ハイフンのみ、{limit}文字以内で入力してください（拡張子不要）。')
    if name.upper() in {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(10)), *(f'LPT{i}' for i in range(10))}:
        raise InputError('Windowsの予約名は使用できません。')
    return name


def default_names(path):
    original = unicodedata.normalize('NFKC', Path(path).stem)
    name = re.sub('[^A-Za-z0-9-]', '', original).upper()[:28] or 'PROGRAM'
    return name, name[:12] + 'BOOT'


def make_loader(machine, program_name, boot_name):
    encoded, offset = ASSETS[machine]
    data = bytearray(base64.b64decode(encoded))
    filename = (program_name + '.mzt').encode('ascii')
    if len(filename) > 32:
        raise InputError('読み込むファイル名が32バイトを超えています。')
    data[offset:offset+33] = filename + b'\r' * (33-len(filename))
    data[1:18] = boot_name.encode('ascii').ljust(17, b'\r')
    return bytes(data)


def parse_start_address(value):
    if isinstance(value, int):
        address = value
    else:
        text = str(value).strip().upper()
        if text.startswith('0X'):
            text = text[2:]
        elif text.startswith('$'):
            text = text[1:]
        if text.endswith('H'):
            text = text[:-1]
        if not re.fullmatch(r'[0-9A-F]{1,4}', text):
            raise InputError('開始アドレスは0000H～FFFFHの16進数で入力してください。')
        address = int(text, 16)
    if not 0 <= address <= 0xffff:
        raise InputError('開始アドレスは0000H～FFFFHの範囲で入力してください。')
    return address


def make_plan(source, program_name, boot_name, machine, basic_kind='使用しない', basic_text='', basic_no_boot=False, start_address=None, mzt_no_boot=None):
    source = Path(source).resolve()
    program_name = valid_name(program_name, 28)
    info = inspect_source(source)
    use_basic = basic_kind != '使用しない'
    requested_entry = None if use_basic or start_address is None else parse_start_address(start_address)
    if use_basic and info['kind'] != 'state':
        raise InputError('BASIC文字入力はステートファイルを選択した場合だけ利用できます。')
    if basic_no_boot and not use_basic:
        raise InputError('BOOTを作成しない設定は、BASICを選択した場合に利用できます。')
    output = source.parent / (program_name + '.mzt')
    if info['kind'] == 'state':
        ram = info['ram']
        if use_basic:
            ram = bytearray(patch_basic_buffer(ram, basic_kind, basic_text))
            note = f'{basic_kind}: {BASIC_BUFFERS[basic_kind]:04X}Hへ文字列＋CRを設定しました。'
            if basic_no_boot:
                data = bytes(mzt_header(program_name, 0xF800, entry=0x135C)) + ram[:0xF800]
                need_boot = False
                note += (' RAM先頭は変更せず、0000H～F7FFH（F800Hバイト）を保存しました。'
                         ' ヘッダの実行先は135CHです。BOOTは未作成です。MZTをSDから直接起動してください。')
            else:
                # Default reset-based BASIC startup scheme.
                ram[:3] = b'\xC3\x5C\x13'
                data = bytes(mzt_header(program_name, 65535, last=ram[-1])) + ram[:-1]
                need_boot = True
                note += (' RAM先頭にJP 135CHを設定した64KBイメージとBOOTを作成しました。'
                         ' MZTヘッダの実行先は0000Hです。BOOTを起動してください。')
        else:
            if requested_entry:
                ram = bytearray(ram)
                ram[:3] = b'\xC3' + struct.pack('<H', requested_entry)
            data = bytes(mzt_header(program_name, 65535, last=ram[-1])) + ram[:-1]
            need_boot = True
            note = 'ステートの通常RAM 64KBをMZT化します。CPUレジスタ・VRAMは復元せず、0000Hから起動します。'
            if requested_entry:
                note += f' RAM先頭をJP {requested_entry:04X}Hに変更しました。'
    else:
        data = info['data']
        size, load, entry = parse_mzt(data)
        if requested_entry is not None:
            entry = requested_entry
        end = load + size - 1
        direct_possible = size <= 0xF800 and end <= 0xF7FF
        if mzt_no_boot is True and not direct_possible:
            raise InputError('読み込み終了位置がF7FFHを超えるため、BOOTなしでは作成できません。')
        need_boot = not direct_possible if mzt_no_boot is None else not mzt_no_boot
        note = f'読み込み範囲 {load:04X}H～{end:04X}H。'
        if not need_boot:
            note += ' F7FFH以内なので、そのままSDから読み込みできます。BOOTは不要のため未作成です。'
        else:
            # BOOT resets to 0000h. Use the effective entry (GUI override,
            # otherwise the source header), replacing the first three bytes.
            ram = bytearray(65536)
            ram[load:load+size] = data[128:]
            if entry:
                ram[:3] = b'\xC3' + struct.pack('<H', entry)
            if load == 0 and size == 65535:
                ram[65535] = data[24]
            data = bytes(mzt_header(program_name, 65535, last=ram[-1])) + ram[:-1]
            note += ' 専用ローダーで起動する64KBイメージへ変換します。範囲外は00Hです。'
            if entry:
                note += f' RAM先頭をJP {entry:04X}Hに変更しました。'
        if not need_boot:
            renamed = bytearray(data)
            renamed[1:18] = program_name.encode('ascii')[:16].ljust(17, b'\r')
            struct.pack_into('<H', renamed, 22, entry)
            data = bytes(renamed)
            note += f' ヘッダの実行先は{entry:04X}Hです。'
    outputs = {output: data}
    if need_boot:
        boot_name = valid_name(boot_name, 16)
        if program_name.casefold() == boot_name.casefold():
            raise InputError('プログラム名とローダー名は別の名前にしてください。')
        boot = source.parent / (boot_name + '.mzt')
        outputs[boot] = make_loader(machine, program_name, boot_name)
    return outputs, note


def write_outputs(outputs):
    """Stage all files first; back up existing targets, restore on any failure."""
    backups, staged, committed = {}, {}, []
    try:
        for dest, data in outputs.items():
            fd, tmp = tempfile.mkstemp(prefix='.mzboot-', suffix='.tmp', dir=dest.parent)
            staged[dest] = Path(tmp)
            with os.fdopen(fd, 'wb') as f:
                f.write(data)
        for dest in outputs:
            if dest.exists():
                i = 0
                while True:
                    suffix = '_org' if i == 0 else f'_org{i}'
                    backup = dest.with_name(dest.stem + suffix + dest.suffix)
                    try:
                        with backup.open('xb') as f:
                            f.write(dest.read_bytes())
                        backups[dest] = backup
                        shutil.copystat(dest, backup)
                        break
                    except FileExistsError:
                        i += 1
        for dest, tmp in staged.items():
            os.replace(tmp, dest)
            committed.append(dest)
    except Exception:
        for dest in reversed(committed):
            if dest in backups:
                shutil.copy2(backups[dest], dest)
            else:
                dest.unlink(missing_ok=True)
        raise
    finally:
        for tmp in staged.values():
            tmp.unlink(missing_ok=True)
    return list(backups.values())


class App:
    def __init__(self, root):
        self.root = root
        root.title(f'MZSDBootMaker version {VERSION}')
        root.geometry('800x620')
        root.minsize(740, 590)
        style = ttk.Style(root)
        style.configure('.', font=('Yu Gothic UI', 10))
        self.source = tk.StringVar()
        self.program = tk.StringVar()
        self.boot = tk.StringVar()
        self.machine = tk.StringVar(value='2000')
        self.start_address = tk.StringVar(value='0000H')
        self.specify_start = tk.BooleanVar(value=False)
        self.entry_before_basic = '0000H'
        self.basic_active = False
        self.mzt_direct_eligible = False
        self.basic_kind = tk.StringVar(value='使用しない')
        self.basic_no_boot = tk.BooleanVar(value=False)
        self.basic = tk.StringVar()
        self.basic_commands = {'SB-5520': 'OUT@232,20:RUN', 'MZ-1Z001': 'RUN', 'MZ-1Z002': 'RUN'}
        self.command_kind = None
        self.basic.trace_add('write', self.remember_basic_command)
        self.status = tk.StringVar(value='参照またはファイルのドロップで選択してください。出力は元ファイルと同じフォルダです。')
        self.selected_source = None
        box = ttk.Frame(root, padding=24)
        box.pack(fill='both', expand=True)
        box.columnconfigure(0, weight=1)
        for row, (label, var) in enumerate([
            ('起動したい元プログラム (エミュレータのステートファイル)', self.source),
            ('起動したいプログラム名', self.program),
            ('ローダープログラム名', self.boot),
        ]):
            ttk.Label(box, text=label).grid(row=row*2, column=0, sticky='w', pady=(0 if row == 0 else 12, 4))
            entry = ttk.Entry(box, textvariable=var)
            entry.grid(row=row*2+1, column=0, sticky='ew')
            if row == 0:
                entry.bind('<FocusOut>', lambda event: self.load_selection())
        ttk.Button(box, text='参照…', command=self.browse).grid(row=1, column=1, padx=(10, 0))
        ttk.Label(box, text='名前は拡張子なし・英数字とハイフン（プログラム28文字／ローダー16文字以内）', foreground='#555555').grid(row=6, column=0, columnspan=2, sticky='w', pady=(6, 14))
        address_row = ttk.Frame(box)
        address_row.grid(row=7, column=0, columnspan=2, sticky='w', pady=(0, 12))
        self.address_check = ttk.Checkbutton(address_row, text='開始アドレスを指定する',
                                             variable=self.specify_start, command=self.toggle_start)
        self.address_check.pack(side='left', padx=(0, 12))
        self.address_entry = ttk.Entry(address_row, textvariable=self.start_address, width=12, state='disabled')
        self.address_entry.pack(side='left')
        ttk.Label(address_row, text='  16進数・初期値0000H（BASIC指定時は135CH固定）').pack(side='left')
        radio = ttk.Frame(box)
        radio.grid(row=8, column=0, columnspan=2, sticky='w')
        ttk.Radiobutton(radio, text='MZ-80B', value='80B', variable=self.machine).pack(side='left', padx=(0, 28))
        ttk.Radiobutton(radio, text='MZ-2000/2200', value='2000', variable=self.machine).pack(side='left')
        basic_row = ttk.Frame(box)
        basic_row.grid(row=9, column=0, columnspan=2, sticky='w', pady=(18, 6))
        ttk.Label(basic_row, text='BASIC文字入力').pack(side='left', padx=(0, 12))
        self.basic_select = ttk.Combobox(basic_row, textvariable=self.basic_kind,
                                        values=['使用しない', *BASIC_BUFFERS],
                                        state='disabled', width=19)
        self.basic_select.pack(side='left')
        self.basic_select.bind('<<ComboboxSelected>>', self.basic_changed)
        self.basic_entry = ttk.Entry(box, textvariable=self.basic, state='disabled')
        self.basic_entry.grid(row=10, column=0, columnspan=2, sticky='ew')
        self.no_boot_check = ttk.Checkbutton(basic_row, text='BOOTを作成しない（F800Hバイト）',
                                            variable=self.basic_no_boot, state='disabled')
        self.no_boot_check.pack(side='left', padx=(16, 0))
        ttk.Label(box, text='ステート選択時のみ。文字列の末尾へCRを追加し、BASICは135CHから起動します。', foreground='#555555').grid(row=11, column=0, columnspan=2, sticky='w', pady=(5, 14))
        ttk.Label(box, textvariable=self.status, wraplength=660).grid(row=12, column=0, columnspan=2, sticky='ew')
        buttons = ttk.Frame(box)
        buttons.grid(row=13, column=0, columnspan=2, sticky='e', pady=(20, 0))
        ttk.Button(buttons, text='作成', command=self.create, width=13).pack(side='left', padx=(0, 10))
        ttk.Button(buttons, text='終了', command=root.destroy, width=13).pack(side='left')
        root.bind('<Return>', lambda e: self.create())
        self.file_drop = WindowsFileDrop(root, self.drop_files) if sys.platform == 'win32' else None

    def toggle_basic(self):
        enabled = str(self.basic_select['state']) == 'readonly' and self.basic_kind.get() != '使用しない'
        self.basic_entry.configure(state='normal' if enabled else 'disabled')
        self.no_boot_check.configure(state='normal' if enabled or self.mzt_direct_eligible else 'disabled',
                                     text='BOOTを作成しない' if self.mzt_direct_eligible else 'BOOTを作成しない（F800Hバイト）')
        if enabled and not self.basic_active:
            self.entry_before_basic = self.start_address.get()
            self.start_address.set('135CH')
        elif not enabled and self.basic_active:
            self.start_address.set(self.entry_before_basic)
        self.basic_active = enabled
        self.address_check.configure(state='disabled' if enabled else 'normal')
        self.toggle_start()
        if not enabled and not self.mzt_direct_eligible:
            self.basic_no_boot.set(False)

    def toggle_start(self):
        enabled = self.specify_start.get() and not self.basic_active
        self.address_entry.configure(state='normal' if enabled else 'disabled')

    def requested_start(self):
        return self.start_address.get() if self.specify_start.get() and not self.basic_active else None

    def basic_changed(self, event=None):
        kind = self.basic_kind.get()
        self.command_kind = kind if kind in BASIC_BUFFERS else None
        if self.command_kind:
            self.basic.set(self.basic_commands[kind])
            self.machine.set('80B' if kind == 'SB-5520' else '2000')
        self.toggle_basic()

    def remember_basic_command(self, *args):
        if self.command_kind:
            self.basic_commands[self.command_kind] = self.basic.get()

    def browse(self):
        path = filedialog.askopenfilename(parent=self.root, title='起動したい元プログラム', filetypes=[
            ('MZファイル', '*.mze *.sta* *.mzt'), ('すべてのファイル', '*.*')])
        if path:
            self.source.set(path)
            self.load_selection()

    def drop_files(self, paths):
        for filename in paths:
            path = Path(filename)
            if path.is_file() and (path.suffix.lower() in ('.mze', '.mzt') or
                                   re.fullmatch(r'\.sta\d+', path.suffix.lower())):
                self.source.set(str(path))
                self.load_selection()
                if len(paths) > 1:
                    self.status.set(self.status.get() + ' 複数ファイルのうち最初の対応ファイルを選択しました。')
                return
        self.status.set('対応ファイル（mze、mzt、sta番号）をドロップしてください。')

    def load_selection(self):
        path = self.source.get().strip()
        if path and path != self.selected_source:
            self.selected_source = path
            self.program.set(default_names(path)[0])
            self.boot.set(default_names(path)[1])
            self.machine.set('2000')
            self.mzt_direct_eligible = False
            self.basic_no_boot.set(False)
            self.basic_kind.set('使用しない')
            self.command_kind = None
            self.basic_select.configure(state='disabled')
            self.toggle_basic()
            self.start_address.set('0000H')
            self.specify_start.set(False)
            self.toggle_start()
            self.entry_before_basic = '0000H'
            try:
                info = inspect_source(path)
                if info['kind'] == 'state':
                    self.basic_select.configure(state='readonly')
                else:
                    size, load, _ = parse_mzt(info['data'])
                    self.mzt_direct_eligible = size <= 0xF800 and load + size <= 0xF800
                    self.basic_no_boot.set(self.mzt_direct_eligible)
                self.toggle_basic()
                if info['hint']:
                    self.machine.set(info['hint'])
                self.status.set(info['detail'])
            except (OSError, InputError) as e:
                self.status.set(str(e))

    def create(self):
        try:
            if not self.source.get().strip():
                raise InputError('元ファイルを選択してください。')
            self.root.configure(cursor='watch')
            self.root.update_idletasks()
            outputs, note = make_plan(self.source.get(), self.program.get(), self.boot.get(), self.machine.get(),
                                      self.basic_kind.get(), self.basic.get(),
                                      self.basic_no_boot.get() if self.basic_active else False, self.requested_start(),
                                      mzt_no_boot=self.basic_no_boot.get() if self.mzt_direct_eligible else None)
            backups = write_outputs(outputs)
            text = note + '\n\n作成したファイル:\n' + '\n'.join(str(p) for p in outputs)
            if backups:
                text += '\n\n既存ファイルのバックアップ:\n' + '\n'.join(str(p) for p in backups)
            self.status.set('作成しました。' + note)
            messagebox.showinfo('作成完了', text, parent=self.root)
        except (OSError, ValueError) as e:
            messagebox.showerror('作成できません', str(e), parent=self.root)
        finally:
            self.root.configure(cursor='')


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == '--self-test':
        for model in ('80B', '2000'):
            result = make_loader(model, 'GAME', 'GAMEBOOT')
            parse_mzt(result)
        probe_root = tk.Tk()
        probe_root.withdraw()
        probe_app = App(probe_root)
        if sys.platform == 'win32':
            assert probe_app.file_drop.previous
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / '日本語 drop test.mzt'
                path.write_bytes(mzt_header('TEST', 16) + b'X' * 16)
                for repeat in range(5):
                    probe_app.file_drop.post_test_drop(path)
                    probe_root.after(150, probe_root.quit)
                    probe_root.mainloop()
                    assert probe_app.source.get() == str(path)
        probe_root.destroy()
        Path(sys.argv[2]).write_text('Embedded loaders and Python runtime OK\n', encoding='ascii')
        raise SystemExit(0)
    root = tk.Tk()
    window = App(root)
    if len(sys.argv) > 1:
        root.after_idle(lambda: window.drop_files(sys.argv[1:]))
    root.mainloop()

