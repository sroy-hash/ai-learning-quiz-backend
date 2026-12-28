import React, { useEffect, useRef, useState } from 'react';
import { Loader2, X } from 'lucide-react';
import { createOrganization } from '@/services/platformService';
import type { Organisation } from '@/types';

interface CreateOrganizationModalProps {
  open: boolean;
  existingOrganisations: Organisation[];
  onClose: () => void;
  onCreated: (org: Organisation) => void;
}

export function CreateOrganizationModal({
  open,
  existingOrganisations,
  onClose,
  onCreated,
}: CreateOrganizationModalProps) {
  const [name, setName] = useState('');
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!open) return;
    setName('');
    setError('');
    setSubmitting(false);
    window.setTimeout(() => inputRef.current?.focus(), 0);

    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !submitting) onClose();
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [open, onClose, submitting]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (submitting) return;
    const trimmed = name.trim();
    if (!trimmed) {
      setError('Organisation name is required.');
      return;
    }

    setError('');
    setSubmitting(true);
    try {
      const result = await createOrganization(trimmed, existingOrganisations);
      if (!result.ok) {
        setError(result.error);
        return;
      }
      onCreated(result.organisation);
      onClose();
    } catch {
      setError('Unable to create organisation right now. Please try again.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-org-modal-title"
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
    >
      <div
        className="ml-modal-backdrop fixed inset-0 bg-graphite/40 backdrop-blur-[1px]"
        onClick={() => !submitting && onClose()}
        aria-hidden="true"
      />
      <form
        onSubmit={handleSubmit}
        noValidate
        className="ml-modal-card relative z-10 w-full max-w-md rounded-md border border-outline-variant bg-surface-container-lowest shadow-xl p-6 flex flex-col gap-5"
      >
        <div className="flex items-start justify-between gap-3">
          <div>
            <h2
              id="create-org-modal-title"
              className="font-headline text-headline-sm text-on-surface"
            >
              Create Organisation
            </h2>
            <p className="font-body text-body-sm text-on-surface-variant mt-0.5">
              New organisations start empty with no inherited courses or members.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            aria-label="Close modal"
            className="p-1 rounded text-on-surface-variant hover:text-on-surface cursor-pointer"
          >
            <X className="w-4 h-4" aria-hidden="true" />
          </button>
        </div>

        <div className="flex flex-col gap-1.5">
          <label
            htmlFor="create-org-name"
            className="font-label text-label-md text-on-surface"
          >
            Organisation Name
          </label>
          <input
            ref={inputRef}
            id="create-org-name"
            name="organisationName"
            type="text"
            required
            autoComplete="organization"
            value={name}
            onChange={(e) => {
              setName(e.target.value);
              if (error) setError('');
            }}
            placeholder="e.g., Horizon AI Institute"
            className="w-full rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md text-on-surface placeholder:text-on-surface-variant focus:border-primary focus:ring-1 focus:ring-primary focus:outline-none"
          />
          {error && (
            <p role="alert" className="font-body text-body-sm text-error">
              {error}
            </p>
          )}
        </div>

        <div className="flex items-center justify-end gap-2.5 pt-2">
          <button
            type="button"
            onClick={onClose}
            disabled={submitting}
            className="px-4 py-2 rounded border border-outline-variant font-label text-label-md text-on-surface hover:border-primary cursor-pointer"
          >
            Cancel
          </button>
          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded bg-primary text-on-primary font-label text-label-md hover:bg-on-primary-container cursor-pointer"
          >
            {submitting && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
            Create Organisation
          </button>
        </div>
      </form>
    </div>
  );
}
