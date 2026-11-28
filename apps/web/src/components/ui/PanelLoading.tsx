/** Loading twin of PanelEmpty: orbit loader plus what is being waited on. */
export function PanelLoading({ title, hint }: { title: string; hint: string }) {
  return (
    <div className="flex flex-col items-center px-4 py-10 text-center" role="status">
      <span className="run-orbit" aria-hidden="true"><i /><i /><i /></span>
      <p className="thinking-shimmer mt-3 text-sm font-medium">{title}</p>
      <p className="mt-1 max-w-[34ch] text-xs leading-5 text-fg-muted">{hint}</p>
    </div>
  )
}
