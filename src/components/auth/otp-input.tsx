"use client";

import { useRef, type ClipboardEvent, type KeyboardEvent } from "react";
import styles from "./otp-input.module.css";

const OTP_LENGTH = 6;

interface OtpInputProps {
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}

export default function OtpInput({ value, onChange, disabled = false }: OtpInputProps) {
  const inputs = useRef<Array<HTMLInputElement | null>>([]);

  function updateDigit(index: number, rawValue: string) {
    const digits = rawValue.replace(/\D/g, "");
    if (digits.length > 1) {
      const next = `${value.slice(0, index)}${digits}${value.slice(index + digits.length)}`.slice(
        0,
        OTP_LENGTH,
      );
      onChange(next);
      inputs.current[Math.min(index + digits.length, OTP_LENGTH - 1)]?.focus();
      return;
    }

    const next = value.split("");
    next[index] = digits;
    onChange(next.join("").slice(0, OTP_LENGTH));
    if (digits && index < OTP_LENGTH - 1) inputs.current[index + 1]?.focus();
  }

  function pasteOtp(event: ClipboardEvent<HTMLInputElement>) {
    const digits = event.clipboardData.getData("text").replace(/\D/g, "").slice(0, OTP_LENGTH);
    if (!digits) return;
    event.preventDefault();
    onChange(digits);
    inputs.current[Math.min(digits.length, OTP_LENGTH - 1)]?.focus();
  }

  function handleKeyDown(index: number, event: KeyboardEvent<HTMLInputElement>) {
    if (event.key === "Backspace" && !value[index] && index > 0) {
      inputs.current[index - 1]?.focus();
    } else if (event.key === "ArrowLeft" && index > 0) {
      inputs.current[index - 1]?.focus();
    } else if (event.key === "ArrowRight" && index < OTP_LENGTH - 1) {
      inputs.current[index + 1]?.focus();
    }
  }

  return (
    <div className={styles.otpGroup} role="group" aria-label="Six-digit verification code">
      {Array.from({ length: OTP_LENGTH }, (_, index) => (
        <input
          key={index}
          ref={(element) => {
            inputs.current[index] = element;
          }}
          aria-label={`Digit ${index + 1} of ${OTP_LENGTH}`}
          autoComplete={index === 0 ? "one-time-code" : "off"}
          autoFocus={index === 0}
          className={styles.otpDigit}
          disabled={disabled}
          inputMode="numeric"
          maxLength={index === 0 ? OTP_LENGTH : 1}
          pattern="[0-9]*"
          type="text"
          value={value[index] ?? ""}
          onChange={(event) => updateDigit(index, event.target.value)}
          onKeyDown={(event) => handleKeyDown(index, event)}
          onPaste={pasteOtp}
        />
      ))}
    </div>
  );
}
