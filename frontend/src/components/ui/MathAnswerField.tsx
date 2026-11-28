'use client';

import { useEffect, useRef } from 'react';

interface MathAnswerFieldProps {
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}

export default function MathAnswerField({ value, onChange, disabled = false }: MathAnswerFieldProps) {
  const hostRef = useRef<HTMLDivElement>(null);
  const fieldRef = useRef<any>(null);
  const onChangeRef = useRef(onChange);

  useEffect(() => { onChangeRef.current = onChange; }, [onChange]);

  useEffect(() => {
    let cancelled = false;
    let field: any;
    void import('mathlive').then((mathlive) => {
      if (cancelled || !hostRef.current) return;
      const Constructor = (mathlive as any).MathfieldElement ?? (mathlive as any).default;
      field = new Constructor();
      field.setAttribute('aria-label', 'Saisie de la réponse mathématique');
      field.setAttribute('placeholder', 'Saisis tes calculs ou ta réponse…');
      field.virtualKeyboardMode = 'onfocus';
      field.smartMode = true;
      field.className = 'tuteur-math-field';
      field.addEventListener('input', () => onChangeRef.current(field.getValue('ascii-math')));
      hostRef.current.replaceChildren(field);
      fieldRef.current = field;
      field.setValue(value, { format: 'ascii-math' });
    });
    return () => {
      cancelled = true;
      field?.remove();
      fieldRef.current = null;
    };
  }, []);

  useEffect(() => {
    const field = fieldRef.current;
    if (field && field.getValue('ascii-math') !== value) {
      field.setValue(value, { format: 'ascii-math' });
    }
  }, [value]);

  useEffect(() => {
    if (fieldRef.current) fieldRef.current.readOnly = disabled;
  }, [disabled]);

  return <div ref={hostRef} className="math-answer-field" />;
}
