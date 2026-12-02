import { forwardRef, type InputHTMLAttributes, type SelectHTMLAttributes } from "react";

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  invalid?: boolean;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  ({ invalid, className = "", ...rest }, ref) => (
    <input
      ref={ref}
      aria-invalid={invalid || undefined}
      className={`h-9 w-full rounded-md border bg-surface px-3 text-[14px] text-ink placeholder:text-text-muted transition-colors duration-(--motion-fast) focus:border-brand focus:outline-none ${
        invalid ? "border-failed" : "border-hairline"
      } ${className}`}
      {...rest}
    />
  ),
);
Input.displayName = "Input";

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  options: { value: string; label: string; disabled?: boolean }[];
  placeholder?: string;
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(
  ({ options, placeholder, className = "", ...rest }, ref) => (
    <select
      ref={ref}
      className={`h-9 w-full rounded-md border border-hairline bg-surface px-3 text-[14px] text-ink transition-colors duration-(--motion-fast) focus:border-brand focus:outline-none disabled:opacity-50 ${className}`}
      {...rest}
    >
      {placeholder ? (
        <option value="" disabled>
          {placeholder}
        </option>
      ) : null}
      {options.map((o) => (
        <option key={o.value} value={o.value} disabled={o.disabled}>
          {o.label}
        </option>
      ))}
    </select>
  ),
);
Select.displayName = "Select";
