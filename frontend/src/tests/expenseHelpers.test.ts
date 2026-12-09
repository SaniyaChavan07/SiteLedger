import { describe, expect, it } from 'vitest';
import { formatAttachmentSize, getAttachmentFileError } from '../pages/expenses/expenseHelpers';

describe('expense attachment helpers', () => {
  it('rejects unsupported extensions and mismatched MIME types', () => {
    expect(getAttachmentFileError(new File(['x'], 'invoice.docx', {
      type: 'application/pdf',
    }))).toBe('Only PDF, JPEG and PNG files are allowed.');
    expect(getAttachmentFileError(new File(['x'], 'invoice.pdf', {
      type: 'image/png',
    }))).toBe('Only PDF, JPEG and PNG files are allowed.');
  });

  it('rejects empty and oversized files', () => {
    expect(getAttachmentFileError(new File([], 'empty.pdf', {
      type: 'application/pdf',
    }))).toBe('File is empty.');

    const oversizedFile = new File(['x'], 'large.pdf', { type: 'application/pdf' });
    Object.defineProperty(oversizedFile, 'size', { value: 5 * 1024 * 1024 + 1 });
    expect(getAttachmentFileError(oversizedFile)).toBe('File must not exceed 5 MB.');
  });

  it('formats file sizes consistently', () => {
    expect(formatAttachmentSize(1024)).toBe('1.0 KB');
    expect(formatAttachmentSize(null)).toBe('');
  });
});
