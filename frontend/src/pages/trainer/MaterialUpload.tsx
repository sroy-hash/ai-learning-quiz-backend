import React, { useState } from 'react';
import { useParams } from 'react-router-dom';
import { CourseLayout } from '@/layouts/CourseLayout';
import { Icon } from '@/components/common/Icon';
import { useAppData } from '@/context/AppDataContext';
import { useAuth } from '@/context/AuthContext';
import type { MaterialItem } from '@/types';

export function MaterialUpload() {
  const { id = 'c1' } = useParams();
  const { orgMaterials, addMaterial, retryMaterial, deleteMaterial, isReadOnly } = useAppData();
  const { currentUser } = useAuth();
  const courseMaterials = orgMaterials.filter((m) => m.courseId === id);

  const [title, setTitle] = useState('');
  const [fileType, setFileType] = useState<MaterialItem['fileType']>('PDF');

  const handleUpload = (e: React.FormEvent) => {
    e.preventDefault();
    if (!title.trim()) return;
    addMaterial({
      courseId: id,
      title: title.trim(),
      fileType,
      sizeLabel: `${(Math.random() * 4 + 0.8).toFixed(1)} MB`,
      pages: Math.floor(Math.random() * 20) + 6,
      chunks: Math.floor(Math.random() * 40) + 18,
      status: 'Ready',
      progress: 100,
      uploadedBy: currentUser?.name ?? 'Rohan Mehta',
      summary: `Indexed mock course resource for AI Tutor grounding and quiz generation (${fileType}).`,
    });
    setTitle('');
  };

  return (
    <CourseLayout>
      <div className="meridian-enter max-w-[1400px] mx-auto px-4 sm:px-6 lg:px-8 py-6 flex flex-col gap-6">
        <section className="bg-surface-container-lowest border border-dashed border-primary/50 rounded-md p-6 flex flex-col gap-4">
          <div className="flex items-start gap-3">
            <span className="w-10 h-10 rounded bg-primary-container text-on-primary-container flex items-center justify-center shrink-0">
              <Icon name="upload_file" className="text-[22px]" />
            </span>
            <div>
              <h2 className="font-headline text-headline-sm text-on-surface">Upload Course Material</h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Simulate uploading PDF, DOCX, Markdown, or VTT transcripts to index them for AI Tutor and Quiz Studio.
              </p>
            </div>
          </div>

          <form onSubmit={handleUpload} className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end">
            <div className="md:col-span-7 flex flex-col gap-1">
              <label htmlFor="mat-title" className="font-label text-label-sm text-on-surface-variant">File name</label>
              <input
                id="mat-title"
                name="materialTitle"
                type="text"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Week_04_Agentic_Workflows.pdf"
                className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              />
            </div>
            <div className="md:col-span-2 flex flex-col gap-1">
              <label htmlFor="mat-type" className="font-label text-label-sm text-on-surface-variant">Format</label>
              <select
                id="mat-type"
                name="materialType"
                value={fileType}
                onChange={(e) => setFileType(e.target.value as MaterialItem['fileType'])}
                className="rounded border border-outline-variant bg-surface px-3 py-2 font-body text-body-md focus:border-primary focus:outline-none"
              >
                <option value="PDF">PDF</option>
                <option value="MD">MD</option>
                <option value="DOCX">DOCX</option>
                <option value="VTT">VTT</option>
                <option value="IPYNB">IPYNB</option>
              </select>
            </div>
            <div className="md:col-span-3">
              <button
                type="submit"
                disabled={isReadOnly}
                className="w-full inline-flex items-center justify-center gap-1.5 rounded bg-primary text-on-primary px-4 py-2.5 font-label text-label-md hover:bg-on-primary-container cursor-pointer"
              >
                <Icon name="cloud_upload" className="text-[18px]" />
                Upload &amp; Index
              </button>
            </div>
          </form>
        </section>

        <section className="bg-surface-container-lowest border border-outline-variant rounded-md overflow-hidden shadow-sm">
          <div className="px-5 py-4 border-b border-outline-variant flex items-center justify-between">
            <h3 className="font-title text-title-md text-on-surface">
              Indexed Documents ({courseMaterials.length})
            </h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] text-left border-collapse">
              <thead>
                <tr className="bg-surface-container-low border-b border-outline-variant font-label text-label-sm text-on-surface-variant">
                  <th className="px-5 py-3">Document</th>
                  <th className="px-5 py-3">Type</th>
                  <th className="px-5 py-3">Size</th>
                  <th className="px-5 py-3">Chunks</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant">
                {courseMaterials.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-5 py-10 text-center font-body text-body-md text-on-surface-variant">
                      No materials uploaded for this course yet. Use the form above to add one.
                    </td>
                  </tr>
                ) : (
                  courseMaterials.map((m) => (
                    <tr key={m.id} className="hover:bg-surface-container-low/40">
                      <td className="px-5 py-3.5">
                        <p className="font-label text-label-md text-on-surface">{m.title}</p>
                        <p className="font-body text-[11px] text-on-surface-variant">
                          Uploaded by {m.uploadedBy} · {m.uploadedAt}
                        </p>
                        {m.error && <p className="font-body text-[11px] text-error mt-0.5">{m.error}</p>}
                      </td>
                      <td className="px-5 py-3.5 font-mono text-mono-sm text-on-surface-variant">{m.fileType}</td>
                      <td className="px-5 py-3.5 font-mono text-mono-sm text-on-surface-variant">{m.sizeLabel}</td>
                      <td className="px-5 py-3.5 font-body text-body-sm tabular-nums">{m.chunks}</td>
                      <td className="px-5 py-3.5">
                        <span
                          className={`px-2 py-0.5 rounded-full font-label text-[11px] ${
                            m.status === 'Ready'
                              ? 'bg-success-container text-on-success-container'
                              : m.status === 'Failed'
                              ? 'bg-error-container text-on-error-container'
                              : 'bg-warning-container text-on-warning-container'
                          }`}
                        >
                          {m.status}
                        </span>
                      </td>
                      <td className="px-5 py-3.5 text-right">
                        <div className="inline-flex items-center gap-3">
                          {m.status === 'Failed' && (
                            <button
                              type="button"
                              disabled={isReadOnly}
                              onClick={() => retryMaterial(m.id)}
                              className="font-label text-label-sm text-primary hover:underline cursor-pointer"
                            >
                              Retry
                            </button>
                          )}
                          <button
                            type="button"
                            disabled={isReadOnly}
                            onClick={() => deleteMaterial(m.id)}
                            className="font-label text-label-sm text-error hover:underline cursor-pointer"
                          >
                            Delete
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </CourseLayout>
  );
}
