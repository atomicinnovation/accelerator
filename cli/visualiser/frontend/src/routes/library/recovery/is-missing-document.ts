import { FetchError } from "../../../api/fetch";

export function isMissingDocument(error: unknown): boolean {
  return error instanceof FetchError && error.status === 404;
}
