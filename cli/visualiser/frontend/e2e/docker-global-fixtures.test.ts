import {
  existsSync,
  mkdirSync,
  mkdtempSync,
  readFileSync,
  rmSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { guardMutableSet } from "./docker-global-setup";
import { releaseMutableSet } from "./docker-global-teardown";

const MANIFEST = "manifest.md";
const FINDING = join("findings", "03-how-do-agents-recover-web.md");

let root: string;
let setDirectory: string;
let snapshotFile: string;
let environment: Record<string, string>;

function write(file: string, content: string): void {
  mkdirSync(dirname(join(setDirectory, file)), { recursive: true });
  writeFileSync(join(setDirectory, file), content);
}

beforeEach(() => {
  root = mkdtempSync(join(tmpdir(), "docker-global-fixtures-"));
  setDirectory = join(root, "mutable-set");
  snapshotFile = join(root, ".e2e-docker-fixture-snapshot.json");
  write(MANIFEST, "a manifest");
  write(FINDING, "a finding");
  environment = {
    E2E_MUTABLE_SET_DIR: setDirectory,
    E2E_HOST_UID: "501",
    E2E_HOST_GID: "20",
    BASE_URL: "http://host.docker.internal:7799",
  };
});

afterEach(() => {
  rmSync(root, { recursive: true, force: true });
});

describe("the Docker lane's guard over its mutable set", () => {
  it("recreates a member a view deleted, and hands every path back to the host", () => {
    const handedBack: [string, number, number][] = [];
    guardMutableSet(environment, snapshotFile);
    rmSync(join(setDirectory, FINDING));

    releaseMutableSet(environment, snapshotFile, (path, uid, gid) =>
      handedBack.push([path, uid, gid]),
    );

    expect(readFileSync(join(setDirectory, FINDING), "utf-8")).toBe(
      "a finding",
    );
    expect(existsSync(snapshotFile)).toBe(false);
    expect(handedBack.map(([path]) => path).sort()).toEqual(
      [
        setDirectory,
        join(setDirectory, MANIFEST),
        join(setDirectory, "findings"),
        join(setDirectory, FINDING),
      ].sort(),
    );
    for (const [, uid, gid] of handedBack) {
      expect([uid, gid]).toEqual([501, 20]);
    }
  });

  it("hands every path and the kept snapshot back to the host when the restore fails", () => {
    const handedBack: string[] = [];
    writeFileSync(snapshotFile, JSON.stringify({ "../escaped.md": "x" }));

    expect(() =>
      releaseMutableSet(environment, snapshotFile, (path) =>
        handedBack.push(path),
      ),
    ).toThrow(/not editable/);

    expect(handedBack.sort()).toEqual(
      [
        setDirectory,
        join(setDirectory, MANIFEST),
        join(setDirectory, "findings"),
        join(setDirectory, FINDING),
        snapshotFile,
      ].sort(),
    );
  });

  it("leaves the origin alone and needs no port file", () => {
    const before = { ...environment };

    guardMutableSet(environment, snapshotFile);
    releaseMutableSet(environment, snapshotFile, () => undefined);

    expect(environment).toEqual(before);
    expect(existsSync(join(root, ".e2e-port"))).toBe(false);
  });

  it("refuses to run without the mutable set's path", () => {
    const { E2E_MUTABLE_SET_DIR: _, ...withoutSet } = environment;

    expect(() => guardMutableSet(withoutSet, snapshotFile)).toThrow(
      /E2E_MUTABLE_SET_DIR/,
    );
  });
});
