const FILE_TYPE_BY_EXTENSION: Record<string, string> = {
  '.pdf': 'application/pdf',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.png': 'image/png',
};
const MAX_FILE_BYTES = 5 * 1024 * 1024;

export function attachmentFileIcon(mimeType: string | null): string {
  if (!mimeType) return '\u{1F4CE}';
  if (mimeType === 'application/pdf') return '\u{1F4C4}';
  if (mimeType.startsWith('image/')) return '\u{1F5BC}';
  return '\u{1F4CE}';
}

export function getAttachmentFileError(file: File): string | null {
  const extension = file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
  if (
    !(extension in FILE_TYPE_BY_EXTENSION) ||
    (file.type !== '' && FILE_TYPE_BY_EXTENSION[extension] !== file.type)
  ) {
    return 'Only PDF, JPEG and PNG files are allowed.';
  }
  if (file.size > MAX_FILE_BYTES) return 'File must not exceed 5 MB.';
  if (file.size === 0) return 'File is empty.';
  return null;
}

export function formatAttachmentSize(bytes: number | null): string {
  if (bytes == null) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

