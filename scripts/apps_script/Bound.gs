/** @OnlyCurrentDoc */

// Use this file with Renderer.gs in the bound project, never Remote.gs.
function studyBoundTarget_() {
  const doc = DocumentApp.getActiveDocument();
  return studyTarget_(doc, doc && doc.getActiveTab());
}

function inspectStudyBound() {
  return studyInspect_(studyBoundTarget_());
}

function appendStudyBound(payloadJson, approval) {
  return studyAppend_(studyBoundTarget_, payloadJson, approval);
}

function verifyStudyBound(payloadJson, approval) {
  return studyVerify_(studyBoundTarget_, payloadJson, approval);
}
