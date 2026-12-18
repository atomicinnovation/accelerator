import contract from "./server-contract.json";

const ADDRESS_MODULE_FILENAME = "/library-document-address.ts";

interface BoundaryRule {
  breach: string;
  isBrokenBy: (source: string) => boolean;
}

function containsAny(...needles: string[]): (source: string) => boolean {
  return (source) => needles.some((needle) => source.includes(needle));
}

const RULES_FOR_EVERY_OTHER_MODULE: BoundaryRule[] = [
  {
    breach: "assembles a /library/<type>/<document> target",
    isBrokenBy: (source) =>
      source.includes("/library/$type/$") ||
      /`\/library\/\$\{[^}]*\}\/\$\{/.test(source),
  },
  {
    breach: "defines a filename-stem helper",
    isBrokenBy: (source) =>
      /\b(?:function|const|let|var)\s+(?:filenameStemOf|fileSlugFromRelPath)\b/.test(
        source,
      ),
  },
  {
    breach: "compares a URL segment against an entry",
    isBrokenBy: (source) =>
      containsAny("=== documentId", "documentId ===")(source) ||
      /\.slug\s*===\s*params\.|\bparams\.\w+\s*===\s*\w+\.slug\b/.test(source),
  },
];

const SET_DOC_TYPE_KEYS = contract.types.types
  .filter((type) => type.set !== null)
  .map((type) => type.key);

function pascalCaseOf(docTypeKey: string): string {
  return docTypeKey
    .split("-")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join("");
}

export const SET_DOC_TYPE_NAMES = SET_DOC_TYPE_KEYS.flatMap((key) => [
  pascalCaseOf(key),
  key,
]);

export const SET_AGNOSTIC_MODULE_FILENAMES = [
  "/router.ts",
  "/LibraryDocView.tsx",
  "/use-active-doc-relpath.ts",
  "/use-library-address.ts",
  "/use-library-document.ts",
  "/use-set-declarations.ts",
  "/document-being-read.ts",
  "/LibraryDocLayout.tsx",
  "/LibraryLinkTo.tsx",
  "/use-library-link.ts",
];

const RULES_AGAINST_NAMING_A_SET_DOC_TYPE: BoundaryRule[] =
  SET_DOC_TYPE_NAMES.map((name) => ({
    breach: `names the ${name} doc type`,
    isBrokenBy: containsAny(name),
  }));

const RULES_FOR_A_SET_AGNOSTIC_MODULE: BoundaryRule[] = [
  ...RULES_FOR_EVERY_OTHER_MODULE,
  ...RULES_AGAINST_NAMING_A_SET_DOC_TYPE,
];

export function isLibraryDocumentAddressModule(path: string): boolean {
  return path.endsWith(ADDRESS_MODULE_FILENAME);
}

function isSetAgnosticModule(path: string): boolean {
  return SET_AGNOSTIC_MODULE_FILENAMES.some((filename) =>
    path.endsWith(filename),
  );
}

function rulesFor(path: string): BoundaryRule[] {
  if (isLibraryDocumentAddressModule(path)) {
    return RULES_AGAINST_NAMING_A_SET_DOC_TYPE;
  }
  if (isSetAgnosticModule(path)) return RULES_FOR_A_SET_AGNOSTIC_MODULE;
  return RULES_FOR_EVERY_OTHER_MODULE;
}

export function libraryAddressingViolations(
  sources: Record<string, string>,
): string[] {
  return Object.entries(sources).flatMap(([path, source]) => {
    const rules = rulesFor(path);
    return rules
      .filter((rule) => rule.isBrokenBy(source))
      .map((rule) => `${path} ${rule.breach}`);
  });
}
