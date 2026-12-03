import { useId, type InputHTMLAttributes, type SelectHTMLAttributes, type TextareaHTMLAttributes } from 'react';
import { cn } from '@/lib/cn';

interface FieldWrapperProps {
  label?: string;
  hint?: string;
  error?: string;
  id?: string;
  children: (controlId: string) => React.ReactNode;
  className?: string;
}

function FieldWrapper({ label, hint, error, id, children, className }: FieldWrapperProps) {
  const generatedId = useId();
  const controlId = id ?? generatedId;
  return (
    <div className={cn('flex flex-col gap-1', className)}>
      {label ? (
        <label htmlFor={controlId} className="text-xs font-medium text-[#142B29]">
          {label}
        </label>
      ) : null}
      {children(controlId)}
      {error ? (
        <p className="text-xs text-[#C62828]" role="alert">
          {error}
        </p>
      ) : hint ? (
        <p className="text-xs text-[#64736F]">{hint}</p>
      ) : null}
    </div>
  );
}

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  hint?: string;
  error?: string;
}

export function Input({ label, hint, error, id, className, ...props }: InputProps) {
  return (
    <FieldWrapper label={label} hint={hint} error={error} id={id}>
      {(controlId) => (
        <input
          id={controlId}
          className={cn(
            'h-9 w-full rounded-lg border bg-white px-3 text-sm text-[#132321] placeholder:text-[#758480]',
            'focus:outline-none focus-visible:ring-2 focus-visible:ring-[#142B29] focus-visible:border-[#142B29]',
            error ? 'border-[#C62828]' : 'border-[#D9E1DC]',
            className
          )}
          {...props}
        />
      )}
    </FieldWrapper>
  );
}

interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string;
  hint?: string;
  error?: string;
}

export function Textarea({ label, hint, error, id, className, ...props }: TextareaProps) {
  return (
    <FieldWrapper label={label} hint={hint} error={error} id={id}>
      {(controlId) => (
        <textarea
          id={controlId}
          className={cn(
            'w-full rounded-lg border bg-white px-3 py-2 text-sm text-[#132321] placeholder:text-[#758480]',
            'focus:outline-none focus-visible:ring-2 focus-visible:ring-[#142B29] focus-visible:border-[#142B29]',
            error ? 'border-[#C62828]' : 'border-[#D9E1DC]',
            className
          )}
          {...props}
        />
      )}
    </FieldWrapper>
  );
}

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  hint?: string;
  error?: string;
}

export function Select({ label, hint, error, id, className, children, ...props }: SelectProps) {
  return (
    <FieldWrapper label={label} hint={hint} error={error} id={id}>
      {(controlId) => (
        <select
          id={controlId}
          className={cn(
            'h-9 w-full rounded-lg border bg-white px-2.5 text-sm text-[#132321]',
            'focus:outline-none focus-visible:ring-2 focus-visible:ring-[#142B29] focus-visible:border-[#142B29]',
            error ? 'border-[#C62828]' : 'border-[#D9E1DC]',
            className
          )}
          {...props}
        >
          {children}
        </select>
      )}
    </FieldWrapper>
  );
}

interface CheckboxProps extends Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label: string;
  description?: string;
}

export function Checkbox({ label, description, id, className, ...props }: CheckboxProps) {
  const generatedId = useId();
  const controlId = id ?? generatedId;
  return (
    <label htmlFor={controlId} className={cn('inline-flex items-start gap-2.5 cursor-pointer', className)}>
      <input
        id={controlId}
        type="checkbox"
        className="mt-0.5 h-4 w-4 rounded border-[#BCC7C1] text-[#142B29] focus:ring-[#142B29] accent-[#142B29]"
        {...props}
      />
      <span className="text-sm text-[#132321]">
        <span className="font-medium">{label}</span>
        {description ? <span className="block text-xs text-[#64736F]">{description}</span> : null}
      </span>
    </label>
  );
}
