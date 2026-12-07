import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  DatabaseZap,
  FileCode,
  FileText,
  FolderOpen,
  Loader2,
  RefreshCw,
  Search,
  Trash2,
  Upload,
  X,
} from 'lucide-react';
import { Card } from '../components/Card';
import { EmptyState } from '../components/EmptyState';
import { PageHeader } from '../components/PageHeader';
import { useAuth } from '../contexts/AuthContext';
import { apiClient } from '../services/api';
import type { KnowledgeDocument, PropertyItem, RetrievedSource } from '../types';

const CATEGORIES = [
  'All',
  'Brochures',
  'Project Specifications',
  'Price Sheets',
  'Locality Guides',
  'Legal & RERA',
  'FAQs',
  'General',
];

export const KnowledgeBasePage: React.FC = () => {
  const { user } = useAuth();
  const canManage = user?.role === 'admin' || user?.role === 'sales_manager';

  const [documents, setDocuments] = useState<KnowledgeDocument[]>([]);
  const [selectedCategory, setSelectedCategory] = useState<string>('All');
  const [docFilterQuery, setDocFilterQuery] = useState<string>('');

  // Semantic query state
  const [query, setQuery] = useState<string>('');
  const [results, setResults] = useState<RetrievedSource[]>([]);
  const [searchPerformed, setSearchPerformed] = useState<boolean>(false);
  const [available, setAvailable] = useState<boolean>(true);
  const [searching, setSearching] = useState<boolean>(false);
  const [searchError, setSearchError] = useState<string | null>(null);

  // Management states
  const [loading, setLoading] = useState<boolean>(true);
  const [reindexing, setReindexing] = useState<boolean>(false);
  const [uploading, setUploading] = useState<boolean>(false);
  const [deletingId, setDeletingId] = useState<number | string | null>(null);
  const [confirmDeleteDoc, setConfirmDeleteDoc] = useState<KnowledgeDocument | null>(null);
  const [feedbackMsg, setFeedbackMsg] = useState<{ type: 'success' | 'error'; text: string } | null>(null);

  // Upload modal states
  const [showUploadModal, setShowUploadModal] = useState<boolean>(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadTitle, setUploadTitle] = useState<string>('');
  const [uploadCategory, setUploadCategory] = useState<string>('Brochures');
  const [uploadPropertyId, setUploadPropertyId] = useState<string>('');
  const [propertiesList, setPropertiesList] = useState<PropertyItem[]>([]);
  const [isDragOver, setIsDragOver] = useState<boolean>(false);

  const modalFileInputRef = useRef<HTMLInputElement | null>(null);

  const loadDocuments = async () => {
    setLoading(true);
    setFeedbackMsg(null);
    try {
      const [docs, propResp] = await Promise.all([
        apiClient.getKnowledgeDocuments(),
        apiClient.searchProperties({ page_size: 100 }).catch(() => null),
      ]);
      setDocuments(docs);
      if (propResp?.items) setPropertiesList(propResp.items);
    } catch (err) {
      setDocuments([]);
      setFeedbackMsg({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to load knowledge documents.',
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadDocuments();
  }, []);

  const handleSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;
    setSearching(true);
    setSearchError(null);
    setSearchPerformed(true);
    try {
      const resp = await apiClient.queryKnowledgeBase(query.trim());
      setAvailable(resp.available);
      setResults(resp.sources);
    } catch (err) {
      setResults([]);
      setSearchError(err instanceof Error ? err.message : 'Semantic retrieval request failed.');
    } finally {
      setSearching(false);
    }
  };

  const handleReindex = async () => {
    setReindexing(true);
    setFeedbackMsg(null);
    try {
      const resp = await apiClient.reindexKnowledgeBase();
      setFeedbackMsg({
        type: 'success',
        text: `Knowledge base index rebuilt successfully (${resp.indexed_chunks} chunks indexed across agency documents).`,
      });
      await loadDocuments();
    } catch (err) {
      setFeedbackMsg({
        type: 'error',
        text: err instanceof Error ? err.message : 'Unable to rebuild vector index.',
      });
    } finally {
      setReindexing(false);
    }
  };

  const processFileToUpload = async (file: File, title: string, category: string) => {
    const ext = file.name.slice(file.name.lastIndexOf('.')).toLowerCase();
    const isBinary = ext === '.pdf' || ext === '.docx' || ext === '.doc';

    let payload: {
      filename: string;
      title?: string;
      category?: string;
      property_id?: number;
      content?: string;
      file_base64?: string;
    } = {
      filename: file.name,
      title: title.trim() || file.name,
      category,
      ...(uploadPropertyId ? { property_id: Number(uploadPropertyId) } : {}),
    };

    if (isBinary) {
      const buffer = await file.arrayBuffer();
      const bytes = new Uint8Array(buffer);
      let binary = '';
      for (let i = 0; i < bytes.byteLength; i++) {
        binary += String.fromCharCode(bytes[i]);
      }
      payload.file_base64 = btoa(binary);
    } else {
      payload.content = await file.text();
    }

    setUploading(true);
    setFeedbackMsg(null);
    try {
      const resp = await apiClient.uploadKnowledgeDocument(payload);
      setFeedbackMsg({
        type: 'success',
        text: `Successfully uploaded and indexed "${resp.filename}" (${resp.indexed_chunks} chunks generated).`,
      });
      setShowUploadModal(false);
      setUploadFile(null);
      setUploadTitle('');
      await loadDocuments();
    } catch (err) {
      setFeedbackMsg({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to upload and index document.',
      });
    } finally {
      setUploading(false);
    }
  };

  const handleModalSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadFile) return;
    await processFileToUpload(uploadFile, uploadTitle, uploadCategory);
  };

  const handleDelete = async (doc: KnowledgeDocument) => {
    const docId = doc.document_id || doc.id;
    setDeletingId(docId);
    try {
      await apiClient.deleteKnowledgeDocument(docId);
      setFeedbackMsg({
        type: 'success',
        text: `Document "${doc.title || doc.filename}" deleted from knowledge base and index updated.`,
      });
      setConfirmDeleteDoc(null);
      await loadDocuments();
    } catch (err) {
      setFeedbackMsg({
        type: 'error',
        text: err instanceof Error ? err.message : 'Failed to delete knowledge document.',
      });
    } finally {
      setDeletingId(null);
    }
  };

  const formatFileSize = (bytes?: number) => {
    if (!bytes) return '—';
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  };

  const getFileIcon = (fileType?: string, filename?: string) => {
    const name = (filename || fileType || '').toLowerCase();
    if (name.endsWith('.pdf') || fileType === 'pdf') {
      return <FileText className="h-5 w-5 text-rose-500" />;
    }
    if (name.endsWith('.docx') || name.endsWith('.doc') || fileType === 'docx') {
      return <FileText className="h-5 w-5 text-blue-500" />;
    }
    if (name.endsWith('.md') || name.endsWith('.markdown') || fileType === 'md') {
      return <FileCode className="h-5 w-5 text-indigo-500" />;
    }
    return <FileText className="h-5 w-5 text-slate-500" />;
  };

  const filteredDocs = documents.filter((doc) => {
    const matchesCategory =
      selectedCategory === 'All' ||
      doc.category?.toLowerCase() === selectedCategory.toLowerCase();
    const matchesQuery =
      !docFilterQuery.trim() ||
      doc.title.toLowerCase().includes(docFilterQuery.toLowerCase()) ||
      doc.filename.toLowerCase().includes(docFilterQuery.toLowerCase());
    return matchesCategory && matchesQuery;
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="Knowledge Base & RAG Engine"
        description="Agency-isolated real estate knowledge: upload brochures, specifications, price sheets, and RERA guidelines for AI grounding."
        actions={
          <div className="flex flex-wrap items-center gap-2.5">
            {canManage && (
              <button
                type="button"
                onClick={() => setShowUploadModal(true)}
                className="inline-flex items-center gap-2 rounded-lg bg-propnexa-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-propnexa-700 transition"
              >
                <Upload className="h-3.5 w-3.5" />
                Upload Document
              </button>
            )}
            {canManage && (
              <button
                type="button"
                onClick={() => void handleReindex()}
                disabled={reindexing}
                className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50 disabled:opacity-50 transition"
              >
                <DatabaseZap className={`h-3.5 w-3.5 text-propnexa-600 ${reindexing ? 'animate-pulse' : ''}`} />
                {reindexing ? 'Reindexing...' : 'Rebuild Index'}
              </button>
            )}
            <button
              type="button"
              onClick={() => void loadDocuments()}
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-medium text-slate-700 shadow-sm hover:bg-slate-50 transition"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        }
      />

      {feedbackMsg && (
        <div
          className={`flex items-center justify-between rounded-xl px-4 py-3 text-xs font-medium ${
            feedbackMsg.type === 'success'
              ? 'border border-emerald-200 bg-emerald-50 text-emerald-900'
              : 'border border-rose-200 bg-rose-50 text-rose-900'
          }`}
        >
          <div className="flex items-center gap-2">
            {feedbackMsg.type === 'success' ? (
              <CheckCircle2 className="h-4 w-4 text-emerald-600" />
            ) : (
              <AlertCircle className="h-4 w-4 text-rose-600" />
            )}
            <span>{feedbackMsg.text}</span>
          </div>
          <button
            type="button"
            onClick={() => setFeedbackMsg(null)}
            className="text-slate-400 hover:text-slate-600"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Semantic Retrieval Tester Card */}
      <Card className="space-y-3">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-bold text-slate-900">
              Interactive Semantic Retrieval (RAG Test)
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              Query the agency FAISS vector index to verify exact source chunks retrieved by the AI Assistant.
            </p>
          </div>
          <span className="rounded-md bg-propnexa-50 px-2 py-1 text-[11px] font-semibold text-propnexa-700 border border-propnexa-200">
            Agency Isolated
          </span>
        </div>

        <form onSubmit={(e) => void handleSearch(e)} className="flex gap-2.5">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="e.g., What are the RERA booking cancellation policies? or What are the amenities in Prestige?"
              className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2.5 pl-9 pr-3 text-sm text-slate-900 placeholder-slate-400 focus:border-propnexa-500 focus:bg-white focus:outline-none transition"
            />
          </div>
          <button
            type="submit"
            disabled={!query.trim() || searching}
            className="rounded-xl bg-propnexa-600 px-5 py-2.5 text-xs font-bold text-white hover:bg-propnexa-700 disabled:opacity-50 shadow-sm transition"
          >
            {searching ? 'Querying...' : 'Retrieve Chunks'}
          </button>
        </form>

        {searchError && <p className="text-xs text-rose-600">{searchError}</p>}

        {searchPerformed && !searching && !searchError && !available && (
          <p className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800">
            No relevant documents matched this query above the similarity threshold. The assistant avoids hallucination and notes when information is unavailable.
          </p>
        )}

        {results.length > 0 && (
          <div className="space-y-2.5 pt-2">
            <span className="text-xs font-semibold text-slate-700">
              Retrieved Sources ({results.length}):
            </span>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {results.map((src, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 text-xs space-y-1.5 shadow-sm"
                >
                  <div className="flex items-center justify-between font-bold text-slate-900">
                    <span className="truncate max-w-[240px]">📄 {src.document_name}</span>
                    <span className="rounded bg-propnexa-100 px-2 py-0.5 font-mono text-[11px] text-propnexa-800 font-bold">
                      {(src.score * 100).toFixed(1)}% Match
                    </span>
                  </div>
                  <p className="whitespace-pre-line leading-relaxed text-slate-600 line-clamp-4">
                    "{src.excerpt}"
                  </p>
                </div>
              ))}
            </div>
          </div>
        )}
      </Card>

      {/* Document Library Section */}
      <div className="space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 border-b border-slate-200 pb-3">
          <div className="flex items-center gap-2">
            <BookOpen className="h-5 w-5 text-propnexa-600" />
            <h2 className="text-sm font-bold text-slate-900">
              Indexed Documents Library ({filteredDocs.length})
            </h2>
          </div>

          {/* Search filter within docs */}
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={docFilterQuery}
                onChange={(e) => setDocFilterQuery(e.target.value)}
                placeholder="Filter library..."
                className="rounded-lg border border-slate-200 bg-white py-1.5 pl-8 pr-3 text-xs text-slate-900 placeholder-slate-400 focus:border-propnexa-500 focus:outline-none"
              />
            </div>
          </div>
        </div>

        {/* Category Pills Filter */}
        <div className="flex items-center gap-1.5 overflow-x-auto pb-1">
          {CATEGORIES.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setSelectedCategory(cat)}
              className={`rounded-full px-3 py-1 text-xs font-semibold whitespace-nowrap transition ${
                selectedCategory === cat
                  ? 'bg-propnexa-600 text-white shadow-sm'
                  : 'border border-slate-200 bg-white text-slate-600 hover:bg-slate-50'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        {/* Document Cards Grid */}
        {loading ? (
          <div className="flex h-48 items-center justify-center">
            <Loader2 className="h-6 w-6 animate-spin text-propnexa-600" />
          </div>
        ) : filteredDocs.length === 0 ? (
          <EmptyState
            icon={BookOpen}
            title="No knowledge documents found"
            description={
              docFilterQuery || selectedCategory !== 'All'
                ? 'No documents match the current search or category filter.'
                : 'Upload real estate brochures, project specifications, and price sheets to empower your AI assistant.'
            }
            action={
              canManage && !docFilterQuery && selectedCategory === 'All' ? (
                <button
                  type="button"
                  onClick={() => setShowUploadModal(true)}
                  className="rounded-lg bg-propnexa-600 px-4 py-2 text-xs font-semibold text-white shadow-sm hover:bg-propnexa-700"
                >
                  Upload First Document
                </button>
              ) : undefined
            }
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {filteredDocs.map((doc) => (
              <Card
                key={doc.id}
                className="flex flex-col justify-between hover:border-slate-300 hover:shadow-md transition space-y-3"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <div className="rounded-lg bg-slate-50 p-2 border border-slate-100">
                        {getFileIcon(doc.file_type, doc.filename)}
                      </div>
                      <div className="truncate">
                        <h3 className="text-xs font-bold text-slate-900 truncate" title={doc.title}>
                          {doc.title || doc.filename}
                        </h3>
                        <p className="font-mono text-[10px] text-slate-400 truncate" title={doc.filename}>
                          {doc.filename}
                        </p>
                      </div>
                    </div>
                    <span className="rounded bg-propnexa-50 px-2 py-0.5 text-[10px] font-semibold text-propnexa-700 shrink-0 border border-propnexa-100">
                      {doc.category || 'General'}
                    </span>
                  </div>

                  <div className="mt-4 grid grid-cols-3 gap-2 rounded-xl bg-slate-50/80 p-2.5 text-center text-[11px] border border-slate-100">
                    <div>
                      <span className="text-slate-400 block text-[10px]">Chunks</span>
                      <span className="font-bold text-slate-800">{doc.chunk_count}</span>
                    </div>
                    <div>
                      <span className="text-slate-400 block text-[10px]">Size</span>
                      <span className="font-bold text-slate-800">{formatFileSize(doc.file_size)}</span>
                    </div>
                    <div>
                      <span className="text-slate-400 block text-[10px]">Status</span>
                      <span className="font-bold text-emerald-600">Indexed</span>
                    </div>
                  </div>
                </div>

                <div className="flex items-center justify-between border-t border-slate-100 pt-3 text-[11px] text-slate-500">
                  <span>
                    {doc.character_count ? `${doc.character_count.toLocaleString()} chars` : 'Ready'}
                  </span>
                  {canManage && (
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteDoc(doc)}
                      disabled={deletingId === (doc.document_id || doc.id)}
                      className="rounded p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600 transition"
                      title="Delete document"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>

      {/* Upload Document Modal */}
      {showUploadModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl bg-white shadow-2xl overflow-hidden border border-slate-200">
            <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
              <div className="flex items-center gap-2">
                <Upload className="h-5 w-5 text-propnexa-600" />
                <h3 className="text-base font-bold text-slate-900">Upload Knowledge Document</h3>
              </div>
              <button
                type="button"
                onClick={() => {
                  setShowUploadModal(false);
                  setUploadFile(null);
                  setUploadTitle('');
                }}
                className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
              >
                <X className="h-5 w-5" />
              </button>
            </div>

            <form onSubmit={handleModalSubmit} className="p-6 space-y-4">
              {/* Drag and Drop Zone */}
              <div
                onDragOver={(e) => {
                  e.preventDefault();
                  setIsDragOver(true);
                }}
                onDragLeave={() => setIsDragOver(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setIsDragOver(false);
                  const file = e.dataTransfer.files?.[0];
                  if (file) {
                    setUploadFile(file);
                    if (!uploadTitle) setUploadTitle(file.name.replace(/\.[^/.]+$/, ''));
                  }
                }}
                onClick={() => modalFileInputRef.current?.click()}
                className={`flex flex-col items-center justify-center rounded-2xl border-2 border-dashed p-6 text-center cursor-pointer transition ${
                  isDragOver
                    ? 'border-propnexa-500 bg-propnexa-50/50'
                    : uploadFile
                    ? 'border-emerald-400 bg-emerald-50/30'
                    : 'border-slate-300 hover:border-propnexa-400 hover:bg-slate-50'
                }`}
              >
                <input
                  ref={modalFileInputRef}
                  type="file"
                  accept=".pdf,.docx,.doc,.txt,.md,.markdown"
                  className="hidden"
                  onChange={(e) => {
                    const f = e.target.files?.[0];
                    if (f) {
                      setUploadFile(f);
                      if (!uploadTitle) setUploadTitle(f.name.replace(/\.[^/.]+$/, ''));
                    }
                  }}
                />
                {uploadFile ? (
                  <div className="space-y-1 text-center">
                    <CheckCircle2 className="h-8 w-8 text-emerald-600 mx-auto" />
                    <p className="text-xs font-bold text-slate-900">{uploadFile.name}</p>
                    <p className="text-[11px] text-slate-500">
                      {formatFileSize(uploadFile.size)} • Click or drop to change
                    </p>
                  </div>
                ) : (
                  <div className="space-y-1.5 text-center">
                    <FolderOpen className="h-8 w-8 text-slate-400 mx-auto" />
                    <p className="text-xs font-bold text-slate-800">
                      Drag & drop your document here, or <span className="text-propnexa-600">browse</span>
                    </p>
                    <p className="text-[11px] text-slate-400">
                      Supported formats: PDF, DOCX, TXT, Markdown (Max 25 MB)
                    </p>
                  </div>
                )}
              </div>

              {/* Title Input */}
              <div className="space-y-1">
                <label className="text-xs font-semibold text-slate-700">Document Title</label>
                <input
                  type="text"
                  value={uploadTitle}
                  onChange={(e) => setUploadTitle(e.target.value)}
                  placeholder="e.g., Prestige Palms Brochure & Specifications"
                  className="w-full rounded-xl border border-slate-200 px-3.5 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none"
                />
              </div>

              {/* Category Selector */}
              <div className="space-y-1">
                <label className="text-xs font-semibold text-slate-700">Category</label>
                <select
                  value={uploadCategory}
                  onChange={(e) => setUploadCategory(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none"
                >
                  <option value="Brochures">Property Brochures</option>
                  <option value="Project Specifications">Project Specifications</option>
                  <option value="Price Sheets">Price Sheets & Payment Plans</option>
                  <option value="Locality Guides">Locality & Infrastructure Guides</option>
                  <option value="Legal & RERA">Legal, RERA & Approvals</option>
                  <option value="FAQs">Buyer FAQs & Purchase Guide</option>
                  <option value="General">General Agency Playbook</option>
                </select>
              </div>

              {/* Optional Linked Property Selector */}
              <div className="space-y-1">
                <label className="text-xs font-semibold text-slate-700">
                  Link to Property (Optional — displays brochure on property page)
                </label>
                <select
                  value={uploadPropertyId}
                  onChange={(e) => setUploadPropertyId(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs text-slate-900 focus:border-propnexa-500 focus:outline-none"
                >
                  <option value="">General Agency Knowledge (All Properties)</option>
                  {propertiesList.map((prop) => (
                    <option key={prop.id} value={String(prop.id)}>
                      {prop.property_title} — {prop.locality}, {prop.city}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex items-center justify-end gap-2.5 pt-3 border-t border-slate-100">
                <button
                  type="button"
                  onClick={() => setShowUploadModal(false)}
                  disabled={uploading}
                  className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={!uploadFile || uploading}
                  className="inline-flex items-center gap-2 rounded-lg bg-propnexa-600 px-5 py-2 text-xs font-bold text-white shadow-sm hover:bg-propnexa-700 disabled:opacity-50"
                >
                  {uploading ? (
                    <>
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                      Indexing Chunks...
                    </>
                  ) : (
                    'Upload & Index'
                  )}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Delete Confirmation Dialog */}
      {confirmDeleteDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/60 p-4 backdrop-blur-sm">
          <div className="w-full max-w-sm rounded-2xl bg-white p-6 shadow-2xl border border-slate-200 space-y-4">
            <div className="flex items-center gap-3">
              <div className="rounded-full bg-rose-50 p-2 text-rose-600">
                <Trash2 className="h-5 w-5" />
              </div>
              <h3 className="text-sm font-bold text-slate-900">Confirm Deletion</h3>
            </div>
            <p className="text-xs text-slate-600 leading-relaxed">
              Are you sure you want to delete **"{confirmDeleteDoc.title || confirmDeleteDoc.filename}"**?
              This will remove its text chunks from your agency vector index and re-index remaining documents.
            </p>
            <div className="flex items-center justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setConfirmDeleteDoc(null)}
                className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Cancel
              </button>
              <button
                type="button"
                onClick={() => void handleDelete(confirmDeleteDoc)}
                className="rounded-lg bg-rose-600 px-4 py-1.5 text-xs font-bold text-white hover:bg-rose-700 shadow-sm"
              >
                Delete
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
