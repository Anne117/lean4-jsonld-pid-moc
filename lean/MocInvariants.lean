-- MOC review coverage model. No Mathlib.
namespace Moc

structure Review where
  node : String
  action : String
  expected : String
  deriving DecidableEq, Repr

structure Model where
  changed : List String
  reviews : List Review
  deriving Repr

def hasReview (m : Model) (tag : String) : Bool :=
  m.reviews.any (fun r => r.node == tag)

def covered (m : Model) : Bool :=
  m.changed.all (fun t => hasReview m t)

def complete (r : Review) : Bool :=
  !r.action.isEmpty && !r.expected.isEmpty

def allComplete (m : Model) : Bool :=
  m.reviews.all complete

def check (m : Model) : Bool :=
  covered m && allComplete m

theorem covered_of_check {m : Model} (h : check m = true) : covered m = true := by
  cases hc : covered m <;> cases ha : allComplete m <;>
    simp [check, hc, ha] at h ⊢

theorem complete_of_check {m : Model} (h : check m = true) : allComplete m = true := by
  cases hc : covered m <;> cases ha : allComplete m <;>
    simp [check, hc, ha] at h ⊢

theorem check_sound {m : Model} (h : check m = true) :
    covered m = true ∧ allComplete m = true :=
  ⟨covered_of_check h, complete_of_check h⟩

end Moc
