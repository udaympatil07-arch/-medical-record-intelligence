import { useMemo, useState } from 'react';
import { Badge } from '@/components/ui/Badge';
import type { ClinicalAlert, ClinicalDocument, ClinicalFact, Patient } from '@/types/clinical';

interface GraphNode {
  id: string;
  label: string;
  sublabel: string;
  kind: 'patient' | 'document' | 'drug' | 'allergy' | 'condition' | 'lab' | 'alert';
  x: number;
  y: number;
  color: string;
  flagged?: boolean;
  refDocId?: string;
  refFactId?: string;
  refAlertId?: string;
}

interface GraphEdge {
  from: string;
  to: string;
  label: string;
  flagged?: boolean;
}

interface PatientKnowledgeGraphProps {
  patient: Patient;
  documents: ClinicalDocument[];
  facts: ClinicalFact[];
  alerts: ClinicalAlert[];
  onSelectDocument: (docId: string) => void;
  onSelectFact: (factId: string) => void;
  onSelectAlert: (alertId: string) => void;
}

const NODE_COLORS: Record<GraphNode['kind'], string> = {
  patient: '#142B29',
  document: '#64736F',
  drug: '#142B29',
  allergy: '#C62828',
  condition: '#1F6FB2',
  lab: '#B26A00',
  alert: '#C62828',
};

export function PatientKnowledgeGraph({
  patient,
  documents,
  facts,
  alerts,
  onSelectDocument,
  onSelectFact,
  onSelectAlert,
}: PatientKnowledgeGraphProps) {
  const [selectedNodeId, setSelectedNodeId] = useState<string>('node-patient');

  const { nodes, edges } = useMemo(() => {
    const builtNodes: GraphNode[] = [];
    const builtEdges: GraphEdge[] = [];

    const openFlaggedFactIds = new Set<string>();
    alerts
      .filter((a) => a.reviewStatus === 'open')
      .forEach((a) => a.relatedFactIds.forEach((fid) => openFlaggedFactIds.add(fid)));

    builtNodes.push({
      id: 'node-patient',
      label: patient.name,
      sublabel: patient.mrn,
      kind: 'patient',
      x: 430,
      y: 230,
      color: NODE_COLORS.patient,
    });

    const shownDocs = documents.slice(0, 5);
    shownDocs.forEach((doc, idx) => {
      const y = 70 + idx * 82;
      const nodeId = `node-doc-${doc.id}`;
      builtNodes.push({
        id: nodeId,
        label: doc.title.length > 22 ? `${doc.title.slice(0, 22)}…` : doc.title,
        sublabel: `${doc.date} • ${doc.language}`,
        kind: 'document',
        x: 115,
        y,
        color: NODE_COLORS.document,
        refDocId: doc.id,
      });
      builtEdges.push({ from: 'node-patient', to: nodeId, label: 'source' });
    });

    const shownFacts = facts.slice(0, 7);
    shownFacts.forEach((fact, idx) => {
      const y = 52 + idx * 62;
      const kind: GraphNode['kind'] =
        fact.category === 'medication'
          ? 'drug'
          : fact.category === 'allergy'
          ? 'allergy'
          : fact.category === 'lab'
          ? 'lab'
          : 'condition';
      const isFlagged = openFlaggedFactIds.has(fact.id);
      const nodeId = `node-fact-${fact.id}`;
      builtNodes.push({
        id: nodeId,
        label: fact.normalizedTerm.length > 26 ? `${fact.normalizedTerm.slice(0, 26)}…` : fact.normalizedTerm,
        sublabel: `${fact.correctedValue ?? fact.value} ${fact.unit ?? ''}`.trim(),
        kind,
        x: 735,
        y,
        color: NODE_COLORS[kind],
        flagged: isFlagged,
        refFactId: fact.id,
        refDocId: fact.documentId,
      });

      const docNodeId = `node-doc-${fact.documentId}`;
      if (shownDocs.some((d) => d.id === fact.documentId)) {
        builtEdges.push({
          from: docNodeId,
          to: nodeId,
          label: `p.${fact.pageNumber}`,
          flagged: isFlagged,
        });
      } else {
        builtEdges.push({
          from: 'node-patient',
          to: nodeId,
          label: fact.date,
          flagged: isFlagged,
        });
      }
    });

    const shownAlerts = alerts.slice(0, 3);
    shownAlerts.forEach((alert, idx) => {
      const x = 320 + idx * 120;
      const y = idx === 1 ? 62 : 405;
      const nodeId = `node-alert-${alert.id}`;
      const isOpen = alert.reviewStatus === 'open';
      builtNodes.push({
        id: nodeId,
        label: alert.title.length > 20 ? `${alert.title.slice(0, 20)}…` : alert.title,
        sublabel: `${alert.reviewPriority.toUpperCase()} • ${alert.reviewStatus}`,
        kind: 'alert',
        x,
        y,
        color: isOpen ? '#C62828' : '#2E7D32',
        flagged: isOpen,
        refAlertId: alert.id,
      });

      alert.relatedFactIds.forEach((fid) => {
        if (shownFacts.some((f) => f.id === fid)) {
          builtEdges.push({
            from: `node-fact-${fid}`,
            to: nodeId,
            label: isOpen ? 'FLAGGED' : 'reviewed',
            flagged: isOpen,
          });
        }
      });
    });

    return { nodes: builtNodes, edges: builtEdges };
  }, [patient, documents, facts, alerts]);

  const nodeMap = useMemo(() => new Map(nodes.map((n) => [n.id, n])), [nodes]);
  const selectedNode = nodeMap.get(selectedNodeId) ?? nodes[0];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2 rounded-lg border border-[#D9E1DC] bg-[#F4F7F4] px-3 py-2 text-xs">
        <span className="font-semibold text-[#142B29]">Node Legend:</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-[#142B29]" /> Patient</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-[#64736F]" /> Document</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-[#C2D94E] border border-[#142B29]" /> Drug</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-[#C62828]" /> Allergy / Alert</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-[#1F6FB2]" /> Condition</span>
        <span className="inline-flex items-center gap-1.5"><span className="h-2.5 w-2.5 rounded-full bg-[#B26A00]" /> Lab Result</span>
        <span className="inline-flex items-center gap-1.5 font-medium text-[#C62828]">
          <span className="inline-block h-0.5 w-5 border-t-2 border-dashed border-[#C62828]" /> Flagged Path (dashed thick)
        </span>
      </div>

      <div className="overflow-x-auto rounded-xl border border-[#D9E1DC] bg-white p-2">
        <svg
          viewBox="0 0 880 465"
          className="h-[430px] w-full min-w-[700px]"
          role="img"
          aria-label={`Patient Knowledge Graph for ${patient.name}`}
        >
          {edges.map((edge, idx) => {
            const from = nodeMap.get(edge.from);
            const to = nodeMap.get(edge.to);
            if (!from || !to) return null;
            const midX = (from.x + to.x) / 2;
            const midY = (from.y + to.y) / 2;
            return (
              <g key={`${edge.from}-${edge.to}-${idx}`}>
                <line
                  x1={from.x}
                  y1={from.y}
                  x2={to.x}
                  y2={to.y}
                  stroke={edge.flagged ? '#C62828' : '#C4CFC9'}
                  strokeWidth={edge.flagged ? 2.5 : 1.3}
                  strokeDasharray={edge.flagged ? '6 4' : undefined}
                />
                <text
                  x={midX}
                  y={midY - 4}
                  textAnchor="middle"
                  fontSize="9"
                  fontWeight={edge.flagged ? '700' : '500'}
                  fill={edge.flagged ? '#C62828' : '#64736F'}
                >
                  {edge.label}
                </text>
              </g>
            );
          })}

          {nodes.map((node) => {
            const isSelected = node.id === selectedNodeId;
            const isAlert = node.kind === 'alert';
            const dotColor =
              node.kind === 'patient'
                ? '#C2D94E'
                : node.kind === 'drug'
                ? '#C2D94E'
                : node.color;
            return (
              <g
                key={node.id}
                transform={`translate(${node.x}, ${node.y})`}
                onClick={() => {
                  setSelectedNodeId(node.id);
                  if (node.refDocId) onSelectDocument(node.refDocId);
                  if (node.refFactId) onSelectFact(node.refFactId);
                  if (node.refAlertId) onSelectAlert(node.refAlertId);
                }}
                className="cursor-pointer"
              >
                {isAlert ? (
                  <polygon
                    points="-78,-22 78,-22 86,0 78,22 -78,22 -86,0"
                    fill="#FFFFFF"
                    stroke={node.color}
                    strokeWidth={isSelected ? 3 : 2}
                  />
                ) : (
                  <rect
                    x={-84}
                    y={-22}
                    width={168}
                    height={44}
                    rx={node.kind === 'patient' ? 22 : 8}
                    fill={node.kind === 'patient' ? '#142B29' : '#FFFFFF'}
                    stroke={node.flagged ? '#C62828' : isSelected ? '#C2D94E' : node.color}
                    strokeWidth={isSelected ? 3 : node.flagged ? 2.2 : 1.5}
                    strokeDasharray={node.flagged ? '4 2' : undefined}
                  />
                )}
                <circle
                  cx={-68}
                  cy={0}
                  r={5}
                  fill={dotColor}
                  stroke={node.kind === 'drug' ? '#142B29' : undefined}
                  strokeWidth={node.kind === 'drug' ? 1 : 0}
                />
                <text
                  x={-56}
                  y={-3}
                  fontSize="10.5"
                  fontWeight="600"
                  fill={node.kind === 'patient' ? '#FFFFFF' : '#132321'}
                >
                  {node.label}
                </text>
                <text
                  x={-56}
                  y={11}
                  fontSize="9"
                  fill={node.kind === 'patient' ? '#D3DDD9' : '#64736F'}
                >
                  {node.sublabel}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {selectedNode ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-[#D9E1DC] bg-[#F9FBF9] px-4 py-2.5 text-xs">
          <div>
            <span className="font-semibold text-[#142B29]">Selected Node: {selectedNode.label}</span>
            <span className="ml-2 text-[#64736F]">({selectedNode.sublabel})</span>
          </div>
          <Badge tone={selectedNode.flagged ? 'high' : 'navy'}>
            {selectedNode.flagged ? 'Flagged Relationship' : selectedNode.kind}
          </Badge>
        </div>
      ) : null}
    </div>
  );
}
