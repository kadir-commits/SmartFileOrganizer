
CATEGORIES = {
    "documents": {
        ".pdf", ".doc", ".docx", ".docm", ".odt", ".rtf",
        ".txt", ".md", ".tex", ".xls", ".xlsx", ".xlsm",
        ".csv", ".tsv", ".ppt", ".pptx", ".pptm", ".odp",
        ".epub", ".mobi", ".azw", ".azw3"
    },

    "images": {
        ".jpg", ".jpeg", ".jfif", ".png", ".gif", ".bmp",
        ".tif", ".tiff", ".webp", ".heic", ".heif", ".avif",
        ".svg", ".ico", ".raw", ".cr2", ".cr3", ".nef",
        ".arw", ".dng", ".orf", ".rw2", ".psd", ".ai",
        ".eps", ".xcf"
    },

    "videos": {
        ".mp4", ".m4v", ".mkv", ".avi", ".mov", ".wmv",
        ".flv", ".webm", ".mpg", ".mpeg", ".3gp", ".m2ts",
        ".mts", ".vob", ".ogv"
    },

    "audio": {
        ".mp3", ".wav", ".flac", ".aac", ".m4a", ".ogg",
        ".opus", ".wma", ".aiff", ".aif", ".alac", ".amr",
        ".mid", ".midi"
    },

    "archives": {
        ".zip", ".rar", ".7z", ".tar", ".gz", ".tgz",
        ".bz2", ".xz", ".zst", ".lz", ".lzma", ".cab",
        ".arj"
    },

    "programs": {
        ".exe", ".msi", ".msix", ".appx", ".pkg", ".deb",
        ".rpm", ".appimage", ".apk", ".aab", ".ipa", ".jar"
    },

    "development": {
        ".py", ".pyw", ".ipynb", ".js", ".jsx", ".ts",
        ".tsx", ".html", ".htm", ".css", ".scss", ".php",
        ".java", ".c", ".h", ".cpp", ".hpp", ".cs", ".go",
        ".rs", ".rb", ".swift", ".kt", ".dart", ".lua",
        ".bat", ".cmd", ".ps1", ".sh", ".json", ".jsonl",
        ".xml", ".yaml", ".yml", ".toml", ".ini", ".cfg",
        ".conf", ".sql", ".db", ".sqlite", ".sqlite3"
    },

    "other": set()
}

def classify(files: list) -> list:

    result_list = []
    for file in files:
        found = "other" # If it does not match any extension, it goes into this category.
        extension = file["extension"].lower()

        for category,extensions in CATEGORIES.items():
            if extension in extensions:
                found = category
                break

        result_list.append({**file,"category":found})

    return result_list