import { installOptions } from "@/lib/install";
import { Copyable } from "./Copyable";
import { Tabs } from "./Tabs";

export function InstallTabs() {
  return (
    <Tabs
      label="Install command"
      tabs={installOptions.map((option) => ({
        id: option.id,
        label: option.label,
        content: (
          <>
            <Copyable text={option.command} label={`${option.label} command`} />
            <p className="hint">{option.note}</p>
          </>
        ),
      }))}
    />
  );
}
