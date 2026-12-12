/** One recent photo, memory only. Never persisted; cleared on sign-out or page reload. */
let recent: { id: string; blob: Blob } | undefined

export function rememberScanPhoto(id: string, blob: Blob) {
  recent = { id, blob }
}
export function scanPhoto(id: string): Blob | undefined {
  return recent?.id === id ? recent.blob : undefined
}
export function clearScanPhoto() {
  recent = undefined
}
