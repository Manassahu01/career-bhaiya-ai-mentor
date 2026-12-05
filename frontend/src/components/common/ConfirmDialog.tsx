import { useDialogFocus } from '../common/useDialogFocus';
import React from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import { ConfirmDialogState } from '../../types';
import { Icon } from './Icon';
import { EDITORIAL_EASE } from './MotionPrimitives';

interface ConfirmDialogProps {
  dialog: ConfirmDialogState | null;
  onCancel: () => void;
}

export const ConfirmDialog: React.FC<ConfirmDialogProps> = ({ dialog, onCancel }) => {
  const dialogRef = useDialogFocus(Boolean(dialog), onCancel);
  return (
    <AnimatePresence>
      {dialog && (
        <motion.div
          className="modal-backdrop"
          role="presentation"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.15 }}
          onClick={onCancel}
        >
          <motion.div
            className="modal-dialog"
            ref={dialogRef} role="alertdialog"
            aria-modal="true"
            aria-labelledby="confirmDialogTitle"
            aria-describedby="confirmDialogDesc"
            initial={{ opacity: 0, y: 12, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 8, scale: 0.97 }}
            transition={{ duration: 0.18, ease: EDITORIAL_EASE }}
            onClick={e => e.stopPropagation()}
          >
            <div className="modal-dialog__head">
              <span className="modal-dialog__icon">
                <Icon name="alert" size={18} />
              </span>
              <h3 id="confirmDialogTitle" className="modal-dialog__title">
                {dialog.title}
              </h3>
            </div>
            <p id="confirmDialogDesc" className="modal-dialog__body">
              {dialog.message}
            </p>
            <div className="modal-dialog__actions">
              <button type="button" className="btn btn--quiet btn--sm" onClick={onCancel}>
                Cancel
              </button>
              <button
                type="button"
                className={`btn btn--sm ${dialog.destructive ? 'btn--danger' : 'btn--primary'}`}
                onClick={() => {
                  dialog.onConfirm();
                  onCancel();
                }}
              >
                {dialog.confirmLabel}
              </button>
            </div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};
