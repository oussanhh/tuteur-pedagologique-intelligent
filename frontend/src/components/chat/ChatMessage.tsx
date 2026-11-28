'use client';
import ReactMarkdown from 'react-markdown';
import remarkMath from 'remark-math';
import rehypeKatex from 'rehype-katex';
import { cn } from '@/lib/utils';
import { Bot, User } from 'lucide-react';

interface ChatMessageProps {
  role: 'user' | 'assistant';
  content: string;
  streaming?: boolean;
}

export default function ChatMessage({ role, content, streaming }: ChatMessageProps) {
  const isUser = role === 'user';

  return (
    <div className={cn('flex gap-3 animate-fade-in', isUser ? 'flex-row-reverse' : 'flex-row')}>
      {/* Avatar */}
      <div className={cn(
        'flex-shrink-0 w-9 h-9 rounded-full flex items-center justify-center',
        isUser
          ? 'bg-violet-600'
          : 'bg-slate-100 border border-slate-200'
      )}>
        {isUser ? (
          <User className="w-5 h-5 text-slate-950" />
        ) : (
          <Bot className="w-5 h-5 text-violet-600" />
        )}
      </div>

      {/* Bulle */}
      <div className={cn(
        'max-w-[85%] px-4 py-3 text-sm leading-relaxed',
        isUser ? 'chat-bubble-user' : 'chat-bubble-assistant'
      )}>
        {isUser ? (
          <p className="whitespace-pre-wrap">{content}</p>
        ) : (
          <div className="prose-tuteur">
            <ReactMarkdown
              remarkPlugins={[remarkMath]}
              rehypePlugins={[rehypeKatex]}
              components={{
                p: ({ children }) => <p className="mb-2 last:mb-0">{children}</p>,
                h2: ({ children }) => <h2 className="text-sm font-bold text-slate-800 mt-3 mb-1 flex items-center gap-2">{children}</h2>,
                strong: ({ children }) => <strong className="font-semibold text-violet-700">{children}</strong>,
                ul: ({ children }) => <ul className="list-disc ml-4 my-2 space-y-1">{children}</ul>,
                ol: ({ children }) => <ol className="list-decimal ml-4 my-2 space-y-1">{children}</ol>,
                li: ({ children }) => <li className="text-slate-700">{children}</li>,
                code: ({ children }) => (
                  <code className="bg-slate-100 text-violet-700 px-1.5 py-0.5 rounded text-xs font-mono">{children}</code>
                ),
                blockquote: ({ children }) => (
                  <blockquote className="border-l-4 border-violet-300 pl-3 my-2 text-slate-600 italic">{children}</blockquote>
                ),
              }}
            >
              {content}
            </ReactMarkdown>
            {streaming && (
              <span className="inline-block w-2 h-4 bg-violet-400 animate-pulse-soft ml-0.5 rounded-sm" />
            )}
          </div>
        )}
      </div>
    </div>
  );
}
