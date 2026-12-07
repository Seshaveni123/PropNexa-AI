import React from 'react';
import { Layers } from 'lucide-react';
import { Card } from '../components/Card';
import { PageHeader } from '../components/PageHeader';

interface ModulePlaceholderPageProps {
  title: string;
  eyebrow: string;
  description: string;
  phaseNote: string;
}

export const ModulePlaceholderPage: React.FC<ModulePlaceholderPageProps> = ({
  title,
  eyebrow,
  description,
  phaseNote,
}) => (
  <div className="space-y-6">
    <PageHeader title={title} eyebrow={eyebrow} description={description} />
    <Card className="p-8 text-center">
      <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-propnexa-50 text-propnexa-600">
        <Layers className="h-6 w-6" />
      </div>
      <h2 className="mt-4 font-display text-lg font-bold text-slate-900">
        {title} Module Ready for Phase 2+
      </h2>
      <p className="mx-auto mt-2 max-w-lg text-sm text-slate-500">{phaseNote}</p>
    </Card>
  </div>
);
