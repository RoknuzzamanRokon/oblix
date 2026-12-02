import { Field, TextInput } from "@/components/ui/Field";

/** Empty (not set) or two letters: what the API takes. */
export function nationalityOk(value: string): boolean {
  return /^([A-Z]{2})?$/.test(value);
}

/**
 * The connection's guest nationality / residency: an ISO 3166-1 alpha-2 code, typed in
 * upper case. OBLIX only stores it and returns it in the client's connection list.
 */
export function NationalityField({
  id,
  value,
  onChange,
  disabled = false,
}: {
  id: string;
  value: string;
  onChange: (value: string) => void;
  disabled?: boolean;
}) {
  return (
    <Field
      label="Nationality / residency"
      htmlFor={id}
      hint={
        nationalityOk(value) ? (
          "Country code, e.g. SG; empty = not set. The client reads it from its connections, OBLIX never adds it to a supplier request."
        ) : (
          <span className="text-err-text">Two letters, e.g. SG, BD, AE.</span>
        )
      }
    >
      <TextInput
        id={id}
        className="font-mono"
        value={value}
        maxLength={2}
        disabled={disabled}
        placeholder="SG"
        autoComplete="off"
        spellCheck={false}
        onChange={(e) => onChange(e.target.value.toUpperCase().trim())}
      />
    </Field>
  );
}
