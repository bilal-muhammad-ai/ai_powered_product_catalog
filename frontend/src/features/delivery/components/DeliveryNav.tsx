import { Link, useLocation } from "react-router-dom"

const links = [
  {
    to: "/delivery",
    label: "Delivery boys",
    active: (path: string) => path === "/delivery" || (path.startsWith("/delivery/") && !path.startsWith("/delivery/settings")),
  },
  {
    to: "/delivery/settings",
    label: "Fee settings",
    active: (path: string) => path.startsWith("/delivery/settings"),
  },
]

export function DeliveryNav() {
  const location = useLocation()
  return (
    <nav className="mb-5 flex gap-2 overflow-x-auto pb-1">
      {links.map((link) => {
        const active = link.active(location.pathname)
        return (
          <Link
            key={link.to}
            to={link.to}
            className={`shrink-0 rounded-full px-3 py-1.5 text-sm font-semibold ${
              active ? "bg-pine text-white" : "bg-white text-stone-700 ring-1 ring-line"
            }`}
          >
            {link.label}
          </Link>
        )
      })}
    </nav>
  )
}
