// Use only with Renderer.gs in a separately authorized project; not deployed.
function studyRemoteTarget_() {
  const doc = DocumentApp.openById(STUDY_TARGET_.documentId);
  return studyTarget_(doc, doc.getTab(STUDY_TARGET_.tabId));
}

function inspectStudyRemote() {
  return studyInspect_(studyRemoteTarget_());
}

function appendStudyRemote(payloadJson, approval) {
  return studyAppend_(studyRemoteTarget_, payloadJson, approval);
}

function verifyStudyRemote(payloadJson, approval) {
  return studyVerify_(studyRemoteTarget_, payloadJson, approval);
}
