import { Link } from 'react-router-dom';
import type { Topic } from '@/types';
import { SUBTLE } from './ui';

export function TopicPicker({ courseId, topics, picked, onChange }: {
  courseId: string;
  topics: Topic[];
  picked: string[];
  onChange: (ids: string[]) => void;
}) {
  if (topics.length === 0) {
    return (
      <p className={SUBTLE}>
        This course has no topics yet, so all its material is used. <Link to={`/courses/${courseId}/topics`} className="text-primary underline">Add topics</Link> to choose a part of it.
      </p>
    );
  }
  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="font-label text-label-md text-on-surface mb-1.5">Topics (none chosen: all material)</legend>
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
        {topics.map((t) => (
          <label key={t.id} className="flex items-center gap-2.5 rounded border border-outline-variant px-3 py-2 font-body text-body-sm text-on-surface cursor-pointer hover:border-primary/60">
            <input
              type="checkbox"
              className="accent-primary"
              checked={picked.includes(t.id)}
              onChange={(e) => onChange(e.target.checked ? [...picked, t.id] : picked.filter((x) => x !== t.id))}
            />
            {t.title}
          </label>
        ))}
      </div>
    </fieldset>
  );
}
