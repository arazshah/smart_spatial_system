import { request, downloadArtifact } from './transport';

const safeId = value => {
  if (typeof value !== 'string' || !/^[A-Za-z0-9_-]{1,200}$/.test(value)) throw new Error('Invalid run or artifact ID.');
  return value;
};
const pathFor = runId => `/analysis-runs/${safeId(runId)}`;

export function submitAdaptiveRun(submission, idempotencyKey) {
  if (!submission || typeof submission.query !== 'string' || !submission.query.trim() || !submission.inputs || typeof submission.inputs !== 'object' || Array.isArray(submission.inputs)) throw new Error('Query and named inputs are required.');
  if (typeof idempotencyKey !== 'string' || !/^[A-Za-z0-9_-]{1,200}$/.test(idempotencyKey)) throw new Error('An idempotency key is required.');
  const body = {query:submission.query, inputs:submission.inputs};
  if (submission.goal != null) body.goal = submission.goal;
  if (submission.conversation_id != null) body.conversation_id = safeId(submission.conversation_id);
  return request('/analysis-runs', {method:'POST',headers:{'Idempotency-Key':idempotencyKey},body:JSON.stringify(body)});
}
export const getAdaptiveRun = (runId, signal) => request(pathFor(runId), {signal});
export const getAdaptiveResult = (runId, signal) => request(`${pathFor(runId)}/result`, {signal});
export function getAdaptiveEvents(runId, after = 0, limit = 100, signal) {
  if (!Number.isSafeInteger(after) || after < 0 || !Number.isSafeInteger(limit) || limit < 1 || limit > 500) throw new Error('Invalid event cursor.');
  return request(`${pathFor(runId)}/events?after=${after}&limit=${limit}`, {signal});
}
export function answerAdaptiveQuestion(runId, answer) {
  if (typeof answer?.question_id !== 'string' || !Number.isSafeInteger(answer?.expected_revision) || answer.expected_revision < 0 || !answer?.answer || typeof answer.answer !== 'object') throw new Error('Current question and revision are required.');
  return request(`${pathFor(runId)}/clarifications`, {method:'POST',body:JSON.stringify({question_id:answer.question_id,expected_revision:answer.expected_revision,answer:answer.answer})});
}
export const cancelAdaptiveRun = runId => request(`${pathFor(runId)}/cancellation`, {method:'POST'});
export const downloadAdaptiveArtifact = (runId, artifactId, options) => downloadArtifact(`${pathFor(runId)}/artifacts/${safeId(artifactId)}`, options);

export function reviseAdaptiveGoal(runId, revision) {
  if (!Number.isSafeInteger(revision?.expected_revision) || revision.expected_revision < 0 || !Array.isArray(revision.requirements) || !revision.requirements.length || !revision.query_spec || typeof revision.query_spec !== 'object') throw new Error('Current revision, requirements and plan are required.');
  return request(`${pathFor(runId)}/goal-revisions`, {method:'POST',body:JSON.stringify({expected_revision:revision.expected_revision,requirements:revision.requirements,query_spec:revision.query_spec})});
}
export function pinAdaptiveRun(runId, pinned) {
  if (typeof pinned !== 'boolean') throw new Error('Pin state must be explicit.');
  return request(`${pathFor(runId)}/pin`, {method:'PUT',body:JSON.stringify({pinned})});
}
export function saveConversationPreferences(value) {
  const allowed = new Set(['preferred_unit','preferred_language','preferred_output_format']);
  if (!value || typeof value !== 'object' || !value.preferences || typeof value.preferences !== 'object' || Object.keys(value.preferences).some(key => !allowed.has(key) || typeof value.preferences[key] !== 'string' || value.preferences[key].length > 80)) throw new Error('Invalid conversation preferences.');
  return request('/analysis-runs/conversations/preferences', {method:'PUT',body:JSON.stringify({conversation_id:safeId(value.conversation_id),preferences:value.preferences,opt_out:value.opt_out === true})});
}
export const getConversationPreferences = conversationId => request(`/analysis-runs/conversations/${safeId(conversationId)}/preferences`);
export const deleteConversationPreferences = conversationId => request(`/analysis-runs/conversations/${safeId(conversationId)}/preferences`, {method:'DELETE'});
