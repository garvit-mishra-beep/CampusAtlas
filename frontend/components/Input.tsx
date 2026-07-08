import { ChangeEvent, RefObject } from 'react';

interface InputProps {
  value: string;
  onChange: (e: ChangeEvent<HTMLInputElement>) => void;
  placeholder?: string;
  disabled?: boolean;
  ref?: RefObject<HTMLInputElement>;
  type?: string;
  required?: boolean;
  className?: string;
}

export const Input = ({
  value,
  onChange,
  placeholder = '',
  disabled = false,
  type = 'text',
  required = false,
  ref,
  className = '',
}: InputProps) => {
  return (
    <input
      type={type}
      value={value}
      onChange={onChange}
      placeholder={placeholder}
      disabled={disabled}
      required={required}
      ref={ref}
      className={`flex-1 rounded-lg border px-3 py-2 ${className}`}
    />
  );
};