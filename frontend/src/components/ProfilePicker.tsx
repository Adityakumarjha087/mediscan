import type { Profile } from "@/lib/types";
import { Select } from "./ui/input";

export function ProfilePicker({
  profiles,
  value,
  onChange,
  id = "profile-picker",
}: {
  profiles: Profile[];
  value: number | undefined;
  onChange: (id: number) => void;
  id?: string;
}) {
  return (
    <div className="flex items-center gap-2">
      <label htmlFor={id} className="text-sm text-muted-foreground">
        Family member
      </label>
      <Select id={id} className="w-auto min-w-40" value={value ?? ""} onChange={(e) => onChange(Number(e.target.value))}>
        {profiles.map((p) => (
          <option key={p.id} value={p.id}>
            {p.display_name}
          </option>
        ))}
      </Select>
    </div>
  );
}
