import { useEffect, useRef } from "react";
import { useSelfCauseRegistry } from "./self-cause";
import type { ActionKind, SseEvent } from "./types";
import { useActiveDocRelPath } from "./use-active-doc-relpath";
import { useDocEventsContext } from "./use-doc-events";
import { type ShowToastInput, useToast } from "./use-toast";

type ExternalEdit = Exclude<ActionKind, "deleted">;

const ACTION_VERB: Record<ExternalEdit, string> = {
  created: "created",
  edited: "updated",
};

export const EXTERNAL_EDIT_HEADING = "External edit detected";

export function externalEditMessage(
  relPath: string,
  action: ExternalEdit,
): string {
  return `\`${relPath}\` was ${ACTION_VERB[action]} while you were looking at it.`;
}

export const DOCUMENT_DELETED_HEADING = "Document deleted";

export function documentDeletedMessage(relPath: string): string {
  return `\`${relPath}\` was deleted from disk.`;
}

function toastFor(relPath: string, action: ActionKind): ShowToastInput {
  if (action === "deleted") {
    return {
      heading: DOCUMENT_DELETED_HEADING,
      message: documentDeletedMessage(relPath),
      kind: "warn",
    };
  }
  return {
    heading: EXTERNAL_EDIT_HEADING,
    message: externalEditMessage(relPath, action),
  };
}

/**
 * Headless subscriber — mount once inside the Toast + DocEvents providers.
 * Raises an external-edit toast, or a deletion warning, when a
 * non-self-caused doc-changed event targets the document currently being
 * viewed.
 *
 * Sits in the pre-drop `subscribe` slot (use-doc-events.ts) so it can do its
 * own self-cause check; the shared `defaultSelfCauseRegistry` makes the
 * dispatcher's drop and this hook's check agree byte-for-byte.
 */
export function useExternalEditToast(): void {
  const { subscribe } = useDocEventsContext();
  const registry = useSelfCauseRegistry();
  const { showToast } = useToast();
  const relPath = useActiveDocRelPath();

  const ref = useRef({ relPath, registry, showToast });
  ref.current = { relPath, registry, showToast };

  useEffect(() => {
    const unsubscribe = subscribe((event: SseEvent) => {
      if (event.type !== "doc-changed") return;
      const { relPath, registry, showToast } = ref.current;
      if (relPath === undefined) return;
      if (event.path !== relPath) return;
      if (registry.has(event.etag)) return;
      showToast(toastFor(relPath, event.action));
    });
    return unsubscribe;
  }, [subscribe]);
}
