function activateChromeTabScript(windowVariable, tabVariable) {
  return `set targetTabIndex to 0
repeat with candidateIndex from 1 to (count of tabs of ${windowVariable})
if (id of tab candidateIndex of ${windowVariable}) is (id of ${tabVariable}) then
set targetTabIndex to candidateIndex
exit repeat
end if
end repeat
if targetTabIndex is 0 then error "Chrome tab is no longer available"
set active tab index of ${windowVariable} to targetTabIndex`;
}

module.exports = { activateChromeTabScript };
