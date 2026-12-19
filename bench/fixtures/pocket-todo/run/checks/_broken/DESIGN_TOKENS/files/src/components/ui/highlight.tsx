/** Marks matching text in a todo title. */
export function Highlight({ children }: { children: string }) {
  return <mark className="bg-[#fde68a] px-[3px]">{children}</mark>;
}
