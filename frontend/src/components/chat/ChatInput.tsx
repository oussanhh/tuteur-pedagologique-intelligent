'use client';
import { useState, useRef, KeyboardEvent } from 'react';
import { Send, Lightbulb } from 'lucide-react';
import { cn } from '@/lib/utils';

interface ChatInputProps {
  onSend: (message: string) => void;
  disabled?: boolean;
  placeholder?: string;
}

const QUICK_SUGGESTIONS = [
  'Explique-moi les équations du premier degré',
  'Donne-moi un exercice sur les fractions',
  'Explique-moi le théorème de Pythagore',
  'Je veux pratiquer les pourcentages',
];

export default function ChatInput({ onSend, disabled, placeholder }: ChatInputProps) {
  const [value, setValue] = useState('');
  const [showSuggestions, setShowSuggestions] = useState(false);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const handleSend = () => {
    const msg = value.trim();
    if (!msg || disabled) return;
    onSend(msg);
    setValue('');
    setShowSuggestions(false);
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  };

  const handleInput = () => {
    if (textareaRef.current) {
      textareaRef.current.style.height = 'auto';
      textareaRef.current.style.height = `${Math.min(textareaRef.current.scrollHeight, 160)}px`;
    }
  };

  return (
    <div className="relative">
      {/* Suggestions rapides */}
      {showSuggestions && !value && (
        <div className="absolute bottom-full left-0 right-0 mb-2 bg-slate-100 rounded-2xl border border-slate-200 shadow-lg p-3 z-10">
          <p className="text-xs font-medium text-slate-500 mb-2">Suggestions</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {QUICK_SUGGESTIONS.map((s) => (
              <button
                key={s}
                onClick={() => { setValue(s); setShowSuggestions(false); textareaRef.current?.focus(); }}
                className="text-left px-3 py-2 text-sm text-slate-700 bg-slate-50 hover:bg-violet-50 hover:text-violet-700 rounded-xl transition-colors"
              >
                {s}
              </button>
            ))}
          </div>
        </div>
      )}

      <div className={cn(
        'flex items-end gap-2 p-3 bg-slate-100 rounded-2xl border border-slate-200 shadow-sm',
        'transition-all duration-200',
        !disabled && 'focus-within:border-violet-300 focus-within:shadow-md'
      )}>
        {/* Bouton suggestions */}
        <button
          type="button"
          onClick={() => setShowSuggestions(!showSuggestions)}
          className={cn(
            'p-2 rounded-xl transition-colors',
            showSuggestions ? 'bg-violet-100 text-violet-600' : 'text-slate-400 hover:text-slate-600 hover:bg-slate-50'
          )}
          title="Suggestions"
        >
          <Lightbulb className="w-5 h-5" />
        </button>

        {/* Zone de texte */}
        <textarea
          ref={textareaRef}
          value={value}
          onChange={(e) => { setValue(e.target.value); handleInput(); }}
          onKeyDown={handleKeyDown}
          onFocus={() => setShowSuggestions(false)}
          disabled={disabled}
          rows={1}
          placeholder={placeholder || 'Pose ta question ou demande un exercice... (Entrée pour envoyer)'}
          className={cn(
            'flex-1 resize-none bg-transparent text-sm text-slate-900 placeholder:text-slate-400',
            'focus:outline-none max-h-40',
            'disabled:opacity-50'
          )}
        />

        {/* Bouton envoyer */}
        <button
          type="button"
          onClick={handleSend}
          disabled={!value.trim() || disabled}
          className={cn(
            'p-2 rounded-xl transition-all duration-200',
            value.trim() && !disabled
              ? 'bg-violet-600 text-slate-950 hover:bg-violet-700 shadow-sm hover:shadow-md'
              : 'bg-slate-100 text-slate-300 cursor-not-allowed'
          )}
        >
          <Send className="w-5 h-5" />
        </button>
      </div>

      <p className="text-xs text-slate-400 mt-1.5 ml-1">
        Entrée pour envoyer · Maj+Entrée pour un saut de ligne
      </p>
    </div>
  );
}
