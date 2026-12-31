export const MIN_PASSWORD = 10;

/** For a new password. Browsers offer to create one. */
export function NewPasswordField({ label = "Password" }: { label?: string }) {
  return (
    <label>
      {label}
      <input
        name="new-password"
        type="password"
        autoComplete="new-password"
        minLength={MIN_PASSWORD}
        maxLength={200}
        required
      />
      <span className="field-hint">At least {MIN_PASSWORD} characters</span>
    </label>
  );
}
