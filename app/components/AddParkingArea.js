"use client";

import { useState } from "react";
import { addParkingArea } from "../../services/parkingService";

export default function AddParkingArea() {

  const [form, setForm] = useState({
    name: "",
    location: "",
    totalSlots: "",
    availableSlots: "",
  });

  const [loading, setLoading] = useState(false);
  const [success, setSuccess] = useState("");
  const [error, setError] = useState("");

  function handleChange(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
    setSuccess("");
    setError("");
  }

  async function handleSubmit(e) {
    e.preventDefault();

    const total = parseInt(form.totalSlots, 10);
    const available = parseInt(form.availableSlots, 10);

    if (!form.name.trim()) {
      setError("Parking area name is required.");
      return;
    }
    if (!form.location.trim()) {
      setError("Location is required.");
      return;
    }
    if (isNaN(total) || total < 1) {
      setError("Total slots must be a positive number.");
      return;
    }
    if (isNaN(available) || available < 0) {
      setError("Available slots must be zero or a positive number.");
      return;
    }
    if (available > total) {
      setError("Available slots cannot exceed total slots.");
      return;
    }

    setLoading(true);
    setError("");

    try {
      await addParkingArea({
        name: form.name.trim(),
        location: form.location.trim(),
        totalSlots: total,
        availableSlots: available,
        createdAt: Date.now(),
      });

      setSuccess(`Parking area "${form.name.trim()}" added successfully.`);
      setForm({ name: "", location: "", totalSlots: "", availableSlots: "" });
    } catch {
      setError("Failed to add parking area. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="bg-white p-6 rounded-xl shadow mt-6">
      <h2 className="text-xl font-bold mb-4">Add Parking Area</h2>

      <form onSubmit={handleSubmit} className="grid grid-cols-1 gap-4 sm:grid-cols-2">

        <div className="flex flex-col gap-1">
          <label className="text-sm font-medium text-gray-700">Area Name</label>
          <input
            type="text"
            name="name"
            value={form.name}
            onChange={handleChange}
            placeholder="e.g. Central Park Parking"
            className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
          />
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-sm font-medium text-gray-700">Location / Address</label>
          <input
            type="text"
            name="location"
            value={form.location}
            onChange={handleChange}
            placeholder="e.g. Main St, Downtown"
            className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
          />
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-sm font-medium text-gray-700">Total Slots</label>
          <input
            type="number"
            name="totalSlots"
            value={form.totalSlots}
            onChange={handleChange}
            min="1"
            placeholder="e.g. 100"
            className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
          />
        </div>

        <div className="flex flex-col gap-1">
          <label className="text-sm font-medium text-gray-700">Available Slots</label>
          <input
            type="number"
            name="availableSlots"
            value={form.availableSlots}
            onChange={handleChange}
            min="0"
            placeholder="e.g. 50"
            className="border border-gray-300 rounded-lg px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-blue-400"
          />
        </div>

        {error && (
          <p className="sm:col-span-2 text-sm text-red-500">{error}</p>
        )}

        {success && (
          <p className="sm:col-span-2 text-sm text-green-600">{success}</p>
        )}

        <div className="sm:col-span-2">
          <button
            type="submit"
            disabled={loading}
            className="bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white font-semibold px-6 py-2 rounded-lg transition"
          >
            {loading ? "Adding…" : "Add Parking Area"}
          </button>
        </div>

      </form>
    </div>
  );
}
