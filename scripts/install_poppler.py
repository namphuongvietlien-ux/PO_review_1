#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script tự động tải và cài đặt Poppler cho Windows
"""

import os
import sys
import urllib.request
import zipfile
import shutil
from pathlib import Path

# URL Poppler mới nhất cho Windows 64-bit
POPPLER_RELEASE_URL = "https://github.com/oschwartz10612/poppler-windows/releases/download/v25.07.0-0/Release-25.07.0-0.zip"
POPPLER_VERSION = "25.07.0-0"

# Thư mục cài đặt mặc định
INSTALL_DIR = Path("C:/Tools/poppler-25.07.0")

def download_file(url, dest_path):
    """Tải file từ URL"""
    print(f"Đang tải Poppler từ: {url}")
    print(f"Lưu vào: {dest_path}")
    
    try:
        def progress_hook(count, block_size, total_size):
            percent = int(count * block_size * 100 / total_size)
            sys.stdout.write(f'\rĐã tải: {percent}%')
            sys.stdout.flush()
        
        urllib.request.urlretrieve(url, dest_path, reporthook=progress_hook)
        print("\n✓ Đã tải xong!")
        return True
    except Exception as e:
        print(f"\n✗ Lỗi khi tải: {e}")
        return False

def extract_zip(zip_path, extract_to):
    """Giải nén file zip"""
    print(f"\nĐang giải nén vào: {extract_to}")
    
    try:
        # Tạo thư mục nếu chưa có
        extract_to.mkdir(parents=True, exist_ok=True)
        
        # Giải nén
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            # Kiểm tra cấu trúc zip trước
            entries = zip_ref.namelist()
            if entries:
                first_entry = entries[0]
                root_in_zip = first_entry.split('/')[0] if '/' in first_entry else first_entry.split('\\')[0]
                print(f"  Root directory trong zip: {root_in_zip}")
            
            zip_ref.extractall(extract_to)
            
            # Kiểm tra xem có thư mục con không và di chuyển nội dung
            extracted_items = list(extract_to.iterdir())
            if len(extracted_items) == 1 and extracted_items[0].is_dir():
                actual_extract = extracted_items[0]
                print(f"  Phát hiện thư mục con: {actual_extract.name}")
                # Di chuyển tất cả nội dung lên cấp trên
                for item in actual_extract.iterdir():
                    dest = extract_to / item.name
                    if dest.exists():
                        if dest.is_dir():
                            shutil.rmtree(dest)
                        else:
                            dest.unlink()
                    shutil.move(str(item), str(dest))
                # Xóa thư mục rỗng
                try:
                    actual_extract.rmdir()
                    print(f"  Đã di chuyển nội dung lên {extract_to}")
                except:
                    pass
        
        print("✓ Đã giải nén xong!")
        return True
    except Exception as e:
        print(f"✗ Lỗi khi giải nén: {e}")
        import traceback
        traceback.print_exc()
        return False

def find_poppler_bin(install_dir):
    """Tìm thư mục bin trong Poppler"""
    possible_paths = [
        install_dir / "Library" / "bin",
        install_dir / "bin",
        install_dir / "poppler" / "Library" / "bin",
        install_dir / "Release-25.07.0-0" / "Library" / "bin",
        install_dir / "Release-25.07.0-0" / "bin",
    ]
    
    # Tìm kiếm đệ quy tất cả file pdftotext.exe
    for path in possible_paths:
        if path.exists() and (path / "pdftotext.exe").exists():
            return path
    
    # Tìm kiếm đệ quy trong toàn bộ thư mục
    try:
        for root, dirs, files in os.walk(install_dir):
            if "pdftotext.exe" in files:
                bin_path = Path(root)
                if (bin_path / "pdftotext.exe").exists():
                    print(f"  Tìm thấy pdftotext.exe tại: {bin_path}")
                    return bin_path
    except Exception as e:
        print(f"  Lỗi khi tìm kiếm: {e}")
    
    return None

def verify_installation(poppler_bin_path):
    """Kiểm tra cài đặt có thành công không"""
    pdftotext_exe = poppler_bin_path / "pdftotext.exe"
    if pdftotext_exe.exists():
        print(f"\n✓ Kiểm tra thành công: {pdftotext_exe}")
        return True
    return False

def update_config(poppler_bin_path):
    """Cập nhật đường dẫn Poppler vào config.py"""
    config_file = Path("config.py")
    if not config_file.exists():
        print("\n⚠ File config.py không tồn tại, bỏ qua cập nhật")
        return
    
    try:
        with open(config_file, 'r', encoding='utf-8') as f:
            content = f.read()
        
        # Thay thế đường dẫn Poppler
        import re
        old_pattern = r"POPPLER_PATH = os\.getenv\([^,]+,\s*r?'[^']*'\)"
        new_path = str(poppler_bin_path).replace('\\', '\\\\')
        new_line = f"POPPLER_PATH = os.getenv('POPPLER_PATH', r'{new_path}')"
        
        new_content = re.sub(old_pattern, new_line, content)
        
        if new_content != content:
            with open(config_file, 'w', encoding='utf-8') as f:
                f.write(new_content)
            print(f"\n✓ Đã cập nhật config.py với đường dẫn: {poppler_bin_path}")
        else:
            print(f"\n⚠ Không tìm thấy dòng POPPLER_PATH trong config.py để cập nhật")
            print(f"  Bạn cần cập nhật thủ công: POPPLER_PATH = r'{new_path}'")
    except Exception as e:
        print(f"\n⚠ Lỗi khi cập nhật config.py: {e}")

def main():
    print("="*60)
    print("Cài đặt Poppler cho Windows")
    print("="*60)
    print(f"\nPhiên bản: {POPPLER_VERSION}")
    print(f"Thư mục cài đặt: {INSTALL_DIR}")
    print()
    
    # Kiểm tra xem đã cài đặt chưa
    poppler_bin = find_poppler_bin(INSTALL_DIR)
    if poppler_bin and verify_installation(poppler_bin):
        print(f"\n✓ Poppler đã được cài đặt tại: {poppler_bin}")
        print("Bạn có muốn cài đặt lại không? (y/n): ", end='')
        choice = input().strip().lower()
        if choice != 'y':
            print("Bỏ qua cài đặt.")
            update_config(poppler_bin)
            return
        print("\nĐang xóa thư mục cũ...")
        try:
            if INSTALL_DIR.exists():
                shutil.rmtree(INSTALL_DIR)
        except Exception as e:
            print(f"⚠ Không thể xóa thư mục cũ: {e}")
            print("Vui lòng xóa thủ công và chạy lại script.")
            return
    
    # Tạo thư mục tạm
    temp_dir = Path("temp_poppler_download")
    temp_dir.mkdir(exist_ok=True)
    zip_path = temp_dir / f"poppler-{POPPLER_VERSION}.zip"
    
    try:
        # Bước 1: Tải file
        if not download_file(POPPLER_RELEASE_URL, zip_path):
            print("\n✗ Không thể tải Poppler. Vui lòng kiểm tra kết nối internet.")
            return
        
        # Bước 2: Giải nén
        if not extract_zip(zip_path, INSTALL_DIR):
            print("\n✗ Không thể giải nén Poppler.")
            return
        
        # Bước 3: Tìm thư mục bin
        poppler_bin = find_poppler_bin(INSTALL_DIR)
        if not poppler_bin:
            print("\n✗ Không tìm thấy thư mục bin trong Poppler.")
            print(f"Vui lòng kiểm tra thủ công tại: {INSTALL_DIR}")
            print("\nĐang liệt kê các thư mục và file...")
            try:
                for root, dirs, files in os.walk(INSTALL_DIR):
                    level = root.replace(str(INSTALL_DIR), '').count(os.sep)
                    indent = ' ' * 2 * level
                    print(f"{indent}{os.path.basename(root)}/")
                    subindent = ' ' * 2 * (level + 1)
                    for file in files[:5]:  # Chỉ hiển thị 5 file đầu
                        print(f"{subindent}{file}")
            except:
                pass
            return
        
        # Bước 4: Kiểm tra cài đặt
        if not verify_installation(poppler_bin):
            print("\n✗ Cài đặt không thành công. Không tìm thấy pdftotext.exe")
            return
        
        # Bước 5: Cập nhật config.py
        update_config(poppler_bin)
        
        print("\n" + "="*60)
        print("✅ Cài đặt Poppler thành công!")
        print("="*60)
        print(f"\nĐường dẫn Poppler: {poppler_bin}")
        print("\nBạn có thể:")
        print("1. Sử dụng Poppler ngay (đã cập nhật config.py)")
        print("2. Hoặc thêm vào PATH để dùng toàn hệ thống:")
        print(f"   {poppler_bin}")
        print("\nĐể test, chạy:")
        print(f"   {poppler_bin}\\pdftotext.exe -v")
        
    finally:
        # Xóa file tạm
        try:
            if zip_path.exists():
                zip_path.unlink()
            if temp_dir.exists():
                temp_dir.rmdir()
        except:
            pass

if __name__ == '__main__':
    main()
