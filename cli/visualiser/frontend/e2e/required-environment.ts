export type Environment = Record<string, string | undefined>;

export function required(
  name: string,
  environment: Environment = process.env,
): string {
  const value = environment[name];
  if (!value) {
    throw new Error(
      `${name} must be set by the docker invoke task — refusing to run ` +
        `against an unconfigured origin/channel/locale/fixture set.`,
    );
  }
  return value;
}
