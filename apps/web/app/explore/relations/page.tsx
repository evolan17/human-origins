import { api, Models } from "@origins/api";
import Diagram from "./diagram";
import Network from "./network";
import { T } from "../../language";
export const metadata = { title: "人物关系图" };
export default async function Page() {
  const data = await api<Models["Topic"]>("/library/relations");
  return (
    <>
      <div className="kicker">人物与人物</div>
      <h1>
        <T zh={data.title} en="Connections" />
      </h1>
      <p>
        <T
          zh={data.question}
          en="Arrows indicate mentions in the record. Check each source for the nature of the relationship."
        />
      </p>
      {data.nodes.length ? <Diagram data={data} /> : <p>尚无已核实的关联。</p>}
      <Network />
    </>
  );
}
