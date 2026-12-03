import { useEffect } from 'react';
import { createPortal } from 'react-dom';
import type { ReactNode } from 'react';
import './Modal.css';

interface ModalProps {
  open: boolean;
  onClose: () => void;
  title: string;
  width?: string;
  children: ReactNode;
  footer?: ReactNode;
}

export function Modal({ open, onClose, title, width = '480px', children, footer }: ModalProps) {
  useEffect(() => {
    if (!open) return;
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => { document.body.style.overflow = prev; };
  }, [open]);

  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose]);

  if (!open) return null;

  return createPortal(
    <div className='modal-overlay' onClick={onClose} aria-modal='true' role='dialog' aria-label={title}>
      <div
        className='modal-panel'
        style={{ maxWidth: width }}
        onClick={(e) => e.stopPropagation()}
      >
        <div className='modal-panel__header'>
          <h2 className='modal-panel__title'>{title}</h2>
          <button className='modal-panel__close' onClick={onClose} aria-label='Close modal' type='button'>
            <CloseIcon />
          </button>
        </div>
        <div className='modal-panel__body'>{children}</div>
        {footer && <div className='modal-panel__footer'>{footer}</div>}
      </div>
    </div>,
    document.body
  );
}

function CloseIcon() {
  return (
    <svg width='18' height='18' viewBox='0 0 24 24' fill='none' stroke='currentColor' strokeWidth='2' strokeLinecap='round' aria-hidden='true'>
      <line x1='18' y1='6' x2='6' y2='18' />
      <line x1='6' y1='6' x2='18' y2='18' />
    </svg>
  );
}
