import { api, Models } from "@origins/api";
import { T } from "../../language";
import Atlas from "./viewer";
import Passage from "./journey";
export const metadata = { title: "世界历史地图" };
export default async function Page() {
  const [places, routes] = await Promise.all([
    api<Models["Place"][]>("/library/places"),
    api<Models["Journey"][]>("/library/journeys"),
  ]);
  return (
    <>
      <div className="kicker">
        <T zh="文献与地理" en="Places in sources" />
      </div>
      <h1>
        <T zh="世界历史地图" en="World history map" />
      </h1>
      <p>
        <T
          zh="选取标记，核对原文和地点依据。点位采用现代近似坐标，底图不表示历史疆界。"
          en="Select a marker to view its evidence. Locations are approximate modern coordinates. No historical borders are shown."
        />
      </p>
      {places.length ? (
        <Atlas places={places} />
      ) : (
        <p>暂无可定位的公开资料。</p>
      )}
      {routes.map((route) => (
        <Passage route={route} key={route.title} />
      ))}
    </>
  );
}
