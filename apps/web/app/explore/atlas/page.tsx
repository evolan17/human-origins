import { api, Models } from "@origins/api";
import { T } from "../../language";
import Atlas from "./viewer";
export const metadata = { title: "世界历史地图" };
export default async function Page() {
  const places = await api<Models["Place"][]>("/library/places");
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
    </>
  );
}
