import Link from "next/link";

export default function Home() {
  return (
    <div className="flex items-center justify-center min-h-screen bg-gray-100">

      <div className="bg-white p-10 rounded-xl shadow-lg text-center">

        <h1 className="text-4xl font-bold mb-4">
          Chh. Sambhaji Nagar Municipal Corporation
        </h1>

        <p className="text-gray-500 mb-6">
          Smart City Command Center • Aurangabad
        </p>

        <Link
          href="/dashboard"
          className="bg-blue-600 text-white px-6 py-3 rounded-lg"
        >
          Open Dashboard
        </Link>

      </div>

    </div>
  );
}