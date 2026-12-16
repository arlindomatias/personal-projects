"use client";

import Modal from "./Modal";

interface Props {
  title: string;
  message: string;
  confirmLabel?: string;
  destructive?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

export default function ConfirmDialog({ title, message, confirmLabel = "Confirm", destructive, onConfirm, onCancel }: Props) {
  return (
    <Modal title={title} onClose={onCancel} size="sm">
      <p className="text-sm text-slate-600">{message}</p>
      <div className="mt-6 flex justify-end gap-2">
        <button onClick={onCancel} className="btn-secondary" autoFocus>
          Cancel
        </button>
        <button onClick={onConfirm} className={destructive ? "btn-danger" : "btn-primary"}>
          {confirmLabel}
        </button>
      </div>
    </Modal>
  );
}
