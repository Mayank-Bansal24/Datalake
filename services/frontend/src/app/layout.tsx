import type { Metadata } from 'next'
import './globals.css'
import Sidebar from '@/components/Sidebar'

export const metadata: Metadata = {
  title: { default: 'Loan Lake | Data Platform', template: '%s | Loan Lake' },
  description: 'Real-time loan portfolio analytics and data entry platform powered by Apache Iceberg',
}

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="" />
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet" />
      </head>
      <body className="bg-[#050512] text-white min-h-screen relative overflow-x-hidden font-sans">
        {/* Colorful Abstract Glow Blobs */}
        <div className="absolute top-[-10%] left-[-15%] w-[60vw] h-[60vw] rounded-full bg-purple-600/10 blur-[130px] pointer-events-none z-0" />
        <div className="absolute bottom-[-10%] right-[-10%] w-[50vw] h-[50vw] rounded-full bg-blue-600/10 blur-[130px] pointer-events-none z-0" />
        <div className="absolute top-[35%] right-[-5%] w-[40vw] h-[40vw] rounded-full bg-pink-600/5 blur-[120px] pointer-events-none z-0" />
        <div className="absolute bottom-[30%] left-[20%] w-[30vw] h-[30vw] rounded-full bg-emerald-600/5 blur-[110px] pointer-events-none z-0" />

        <div className="relative z-10">
          <Sidebar />
          <main className="ml-60 min-h-screen">
            {children}
          </main>
        </div>
      </body>
    </html>
  )
}
