export default function TrafficPanel(){

  return(

    <div className="bg-white p-6 rounded-xl shadow">

      <h2 className="font-bold text-lg mb-4">
        Traffic Density
      </h2>

      <div className="space-y-2">

        <div className="flex justify-between">
          <span>NH-65</span>
          <span className="text-red-500">HIGH</span>
        </div>

        <div className="flex justify-between">
          <span>Railway Road</span>
          <span className="text-yellow-500">MEDIUM</span>
        </div>

        <div className="flex justify-between">
          <span>Market Area</span>
          <span className="text-green-600">LOW</span>
        </div>

      </div>

    </div>

  )

}