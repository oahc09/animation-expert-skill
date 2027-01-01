/** Schedule an already owned Rive state-machine instance. No file loader, CDN, audio or hidden clock. */
export function riveDriver(machine, advanceArtboard = null) {
  let dirty = true, active = true;
  function ensure() { if (!active) throw new Error('driver released'); }
  return {
    markDirty() { ensure(); dirty = true; },
    trigger(input) { ensure(); input.asTrigger().fire(); dirty = true; },
    step(seconds) {
      ensure();
      if (!Number.isFinite(seconds) || seconds < 0) throw new RangeError('finite nonnegative seconds expected');
      if (!dirty && seconds === 0) return { applied:false, states:[], eventCount:0 };
      dirty = false;
      try {
        machine.advanceAndApply(seconds);
        if (advanceArtboard) advanceArtboard(seconds);
        const states=Array.from({length:machine.stateChangedCount()},(_,i)=>machine.stateChangedNameByIndex(i));
        return {applied:true,states,eventCount:machine.reportedEventCount()};
      } catch (error) { dirty=true; throw error; }
    },
    close() { active=false; dirty=false; } // caller still owns machine/artboard; do not double-delete.
  };
}
