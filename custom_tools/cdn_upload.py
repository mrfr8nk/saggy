def run(args):
    """Upload a file to Mr Frank CDN via reply."""
    import subprocess
    import tempfile
    import uuid
    from pathlib import Path
    import re
    import json
    import os

    CDN_BASE_URL = "https://mrfranko-cdn.hf.space"
    CDN_API_KEY = "subzero"
    CDN_DEFAULT_PATH = "tela/"

    EXT_MAP = {
        'image/jpeg': '.jpg',
        'image/jpg': '.jpg',
        'image/png': '.png',
        'image/gif': '.gif',
        'image/webp': '.webp',
        'video/mp4': '.mp4',
        'video/quicktime': '.mov',
        'audio/mpeg': '.mp3',
        'application/pdf': '.pdf',
        'application/zip': '.zip',
    }

    def get_extension(file_path):
        ext = Path(file_path).suffix.lower()
        if ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp', '.mp4', '.mov', '.mp3', '.pdf', '.zip']:
            return ext
        return '.dat'

    def format_bytes(bytes_val):
        if bytes_val == 0:
            return '0 Bytes'
        k = 1024
        sizes = ['Bytes', 'KB', 'MB', 'GB']
        i = int(bytes_val.bit_length() // 10)
        i = min(i, len(sizes) - 1)
        return f"{bytes_val / (k ** i):.2f} {sizes[i]}"

    # Args format: {"file_path": "...", "custom_name": "optional"}
    file_path = args.get("file_path")
    custom_name = args.get("custom_name", "")

    if not file_path or not Path(file_path).exists():
        return {"success": False, "error": "File not found"}

    try:
        # Build filename
        ext = get_extension(file_path)
        if custom_name:
            base = re.sub(r'[^\w.-]', '_', custom_name).strip('._')[:60]
            filename = f"{base}{ext}"
        else:
            filename = f"upload_{int(Path.stat(file_path).st_mtime)}{ext}"

        # Create temp dir for upload
        tmp_dir = tempfile.mkdtemp()
        tmp_file = Path(tmp_dir) / filename

        # Copy file
        import shutil
        shutil.copy2(file_path, tmp_file)

        # Upload using curl
        curl_cmd = [
            'curl', '-s', '-X', 'POST',
            f'{CDN_BASE_URL}/upload',
            '-F', f"path={CDN_DEFAULT_PATH}",
            '-H', f"X-API-Key: {CDN_API_KEY}",
            '-F', f"file=@{tmp_file};filename={filename}",
            '--max-time', '30'
        ]

        result = subprocess.run(curl_cmd, capture_output=True, text=True, timeout=35)

        if result.returncode != 0:
            return {"success": False, "error": f"curl failed: {result.stderr}"}

        try:
            response_data = json.loads(result.stdout)
        except json.JSONDecodeError:
            return {"success": False, "error": f"Invalid JSON response: {result.stdout}"}

        if not response_data.get('success'):
            return {"success": False, "error": response_data.get('message', 'Upload failed')}

        cdn_url = response_data.get('cdnUrl') or response_data.get('url')
        file_size = Path(file_path).stat().st_size

        # Cleanup
        shutil.rmtree(tmp_dir, ignore_errors=True)

        return {
            "success": True,
            "url": cdn_url,
            "filename": filename,
            "size": format_bytes(file_size)
        }

    except Exception as e:
        return {"success": False, "error": str(e)}