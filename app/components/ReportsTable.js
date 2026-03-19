"use client";

import { useEffect, useState } from "react";
import { listenReports } from "../../services/reportService";

export default function ReportsTable(){

  const [reports,setReports] = useState([]);

  useEffect(()=>{

    const unsubscribe = listenReports((data)=>{
      setReports(data || []);
    });

    return ()=>unsubscribe();

  },[]);

  return(

    <div className="glass-card p-6">

      <h2 className="text-xl font-bold mb-6 text-blue-300">
        📍 Citizen Reports
      </h2>

      {reports.length === 0 ? (

        <div className="text-gray-400 text-center py-6">
          No reports available
        </div>

      ) : (

        <table className="w-full text-sm text-gray-200">

          <thead>
            <tr className="border-b border-gray-600 text-blue-300">
              <th className="text-left py-3">Title</th>
              <th className="text-left py-3">Type</th>
              <th className="text-left py-3">Status</th>
            </tr>
          </thead>

          <tbody>

            {reports.map((report)=>(
              <tr
                key={report.id}
                className="border-b border-gray-700 hover:bg-blue-900/20 transition"
              >

                <td className="py-3 font-medium">
                  {report.title}
                </td>

                <td className="py-3 text-gray-300">
                  {report.type}
                </td>

                <td className="py-3">

                  <span
                    className={
                      report.status === "Pending"
                        ? "text-orange-400 font-semibold"
                        : report.status === "In Progress"
                        ? "text-blue-400 font-semibold"
                        : "text-green-400 font-semibold"
                    }
                  >
                    {report.status}
                  </span>

                </td>

              </tr>
            ))}

          </tbody>

        </table>

      )}

    </div>

  )

}