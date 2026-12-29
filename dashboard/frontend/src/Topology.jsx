import { memo, useEffect, useRef } from 'react'
import cytoscape from 'cytoscape'

const positions = {
  'node-1': { x: 300, y: 65 },
  'node-2': { x: 79, y: 194 },
  'node-3': { x: 230, y: 256 },
  'node-4': { x: 380, y: 256 },
  'node-5': { x: 521, y: 194 },
}

const stylesheet = [
  { selector: 'node', style: {
    shape:'round-rectangle', width: 108, height: 77, 'background-color': '#12312c', 'border-width': 2,
    'border-color': '#38d99b', label: 'data(label)', color: '#dcece7',
    'font-size': 14, 'font-weight': 700, 'text-valign': 'center',
    'text-margin-y': -2, 'text-wrap': 'wrap', 'text-max-width': 104,
    'line-height': 1.35, 'overlay-opacity': 0,
  } },
  { selector: 'node[status="leader"]', style: {
    'background-color': '#3b2e12', 'border-color': '#f1c75b', 'border-width': 4,
  } },
  { selector: 'node[status="suspect"]', style: {
    'background-color': '#3b2612', 'border-color': '#f49b45',
  } },
  { selector: 'node[status="candidate"]', style: {
    'background-color':'#312455','border-color':'#bc9aff','border-width':4,
  } },
  { selector: 'node[status="crashed"]', style: {
    'background-color': '#41171f', 'border-color': '#ff5a6d', opacity: .72,
  } },
  { selector: 'node[status="rejoining"]', style: {
    'background-color':'#423418','border-color':'#e7a353','border-style':'dashed',
  } },
  { selector: 'node[status="unavailable"]', style: {
    'background-color':'#391a26','border-color':'#de6177','border-style':'dashed',
  } },
  { selector: 'edge', style: {
    width: 2.4, 'arrow-scale':1.3, 'line-color': '#58a493', 'target-arrow-color': '#58a493',
    'target-arrow-shape': 'triangle', 'curve-style': 'bezier', opacity: .88,
  } },
  { selector: 'edge[kind="request"]', style: {
    'line-color':'#ffc262','target-arrow-color':'#ffc262','line-style':'dashed',width:3.5,
  } },
  // With Node 1 still leading, the direct 3-to-5 segment intersects Node 4.
  { selector: 'edge[kind="request"][source="node-3"][target="node-5"]', style: {
    'curve-style':'unbundled-bezier', 'control-point-distances':[-105], 'control-point-weights':[.5],
  } },
  { selector: 'edge[kind="grant"]', style: {
    'line-color':'#89afff','target-arrow-color':'#89afff',width:4,
  } },
  { selector: 'edge[kind="witness"]', style: {
    'line-color': '#a981ff', 'target-arrow-color': '#a981ff', 'line-style': 'dashed', width: 3,
  } },
  { selector: 'edge[kind="reply"]', style: {
    'line-color': '#bc91ff', 'target-arrow-color': '#bc91ff', width: 3.5,
  } },
  { selector: 'edge[kind="drop"]' , style: {
    'line-color': '#f16a78', 'target-arrow-color': '#f16a78', 'line-style': 'dashed', opacity: .82,
  } },
  { selector: 'edge[kind="fl"]', style: {
    'line-color': '#46d7e8', 'target-arrow-color': '#46d7e8', width: 5,
  } },
]

function Topology({ nodes, links }) {
  const host = useRef(null)
  const graph = useRef(null)

  useEffect(() => {
    graph.current = cytoscape({ container: host.current, elements: [], style: stylesheet,
      layout: { name: 'preset' }, userZoomingEnabled: false, userPanningEnabled: false })
    const resize = new ResizeObserver(() => {
      graph.current?.resize()
      graph.current?.fit(undefined, 14)
    })
    resize.observe(host.current)
    return () => { resize.disconnect(); graph.current?.destroy() }
  }, [])

  useEffect(() => {
    if (!graph.current) return
    const center = (nodes.find(n=>n.role==='leader') || nodes.find(n=>n.role==='candidate'))?.id || 'node-1'
    const elements = [
      ...nodes.map(node => {
        const slot = node.id===center?'node-1':node.id==='node-1'?center:node.id
        const role = node.status==='crashed' ? 'CRASHED' : node.role.toUpperCase()
        const label = `${node.label}\n${role}\nT${node.term} · Boot ${node.boot_id}`
        return { data: { ...node, label }, position: positions[slot] }
      }),
      ...links.map((link, index) => ({ data: { id: `e-${index}`, ...link } })),
    ]
    graph.current.batch(() => {
      graph.current.elements().remove()
      graph.current.add(elements)
    })
    graph.current.layout({ name: 'preset', fit: true, padding: 14 }).run()
  }, [nodes, links])

  return <div ref={host} className="h-[340px] w-full" aria-label="Live five-node Raft topology" />
}


// Rebuild only on topology transitions, not every paused WebSocket frame.
export default memo(Topology, (a,b) => JSON.stringify(a) === JSON.stringify(b))
