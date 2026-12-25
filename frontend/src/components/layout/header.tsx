interface HeaderProps {
  title: string;
  description?: string;
}

export function Header({ title, description }: HeaderProps) {
  return (
    <header className="sticky top-0 z-20 border-b border-steel-200 bg-white/95 backdrop-blur supports-[backdrop-filter]:bg-white/85">
      <div className="flex h-16 items-center justify-between px-6 lg:px-8">
        <div className="min-w-0">
          <div className="flex items-center gap-2 text-xs text-steel-500">
            <span>Thirupathy Bright Industries</span>
            <span className="text-steel-300">/</span>
            <span className="text-steel-700">{title}</span>
          </div>
          <h1 className="mt-0.5 truncate text-lg font-semibold tracking-tight text-steel-900">
            {title}
          </h1>
          {description && <p className="sr-only">{description}</p>}
        </div>
        <div className="flex items-center gap-4">
          <div className="hidden text-right sm:block">
            <p className="text-sm font-medium text-steel-800">TBI Admin</p>
            <p className="text-xs text-steel-500">Prototype user</p>
          </div>
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-steel-100 text-xs font-semibold text-steel-700 ring-1 ring-steel-200">
            TA
          </div>
        </div>
      </div>
    </header>
  );
}
