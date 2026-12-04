From gpfsl.lang Require Import notation.
From gpfsl.logic Require Import new_delete.
From gpfsl.examples.smr Require Import notation code_slot_bag_onat code_retired_list.

From iris.prelude Require Import options.

Notation domSize := 3%nat (only parsing).
Notation domLBag := 0%nat (only parsing).
Notation domRSet := 1%nat (only parsing).
Notation domGEpoch := 2%nat (only parsing).

Notation guardSize := 2%nat (only parsing).
Notation guardSlot := 0%nat (only parsing).
Notation guardDom := 1%nat (only parsing).

Definition rcu_domain_new : val := λ: [],
  let: "dom" := new [ #domSize] in
  "dom" +ₗ #domLBag <- slot_bag_new [];;
  "dom" +ₗ #domRSet <- retired_list_new [];;
  "dom" +ₗ #domGEpoch <- #3%nat;;
  "dom".

Definition may_advance_loop : val :=
  rec: "loop" ["slot"; "g_epoch"] :=
    if: "slot" = #NULL then
      #true
    else
      let: "continue" := (λ: [],
        let: "next" :=  !("slot" +ₗ #slotNext) in
        "loop" ["next"; "g_epoch"]
      ) in
      let: "value" := !ᵃᶜ("slot" +ₗ #slotValue) in
      if: #0%nat ≤ "value" then (* activated ("pinned") epoch *)
        if: "value" ≠ "g_epoch" then
          #false
        else
          "continue" []
      else
        "continue" [].

(* If there exists a slot with active epoch not equal to [g_epoch], return [false]. *)
Definition may_advance : val :=
  λ: ["LBag"; "g_epoch"],
    let: "head" := !ᵃᶜ("LBag" +ₗ #slotBagHead) in
    may_advance_loop ["head"; "g_epoch"].

Definition try_advance : val :=
  λ: ["dom"],
    let: "g_epoch" := !ʳˡˣ("dom" +ₗ #domGEpoch) in
    (* Suppose we read e+1.
      This fence transfers observation of e+1 to the fence in activate_loop.
      By monotonicity of the global epoch, no one can enter CS at epoch e. *)
    FenceSC;;
    let: "LBag" := !("dom" +ₗ #domLBag) in
    if: may_advance ["LBag"; "g_epoch"] then
      let: "new_epoch" := "g_epoch" + #1%nat in
      (* technically, this can be store *)
      casʳᵉˡ("dom" +ₗ #domGEpoch, "g_epoch", "new_epoch");;
      "new_epoch"
    else
      "g_epoch".

Definition rcu_domain_do_reclamation_loop : val :=
  rec: "loop" ["rSet"; "rNode"; "g_epoch"] :=
    if: "rNode" = #NULL then
      #☠
    else
      let: "ptr" := retired_node_ptr ["rNode"] in
      let: "epoch" := retired_node_epoch ["rNode"] in
      let: "next" := retired_node_next ["rNode"] in
      ( if: "g_epoch" < "epoch" + #3%nat then
          retired_list_push ["rSet"; "rNode"]
        else
          let: "size" := retired_node_size ["rNode"] in
          delete ["size"; "ptr"];;
          retired_node_drop ["rNode"] );;
      "loop" ["rSet"; "next"; "g_epoch"].

Definition rcu_domain_do_reclamation : val :=
  λ: ["dom"],
    let: "g_epoch" := try_advance ["dom"] in
    let: "rSet" := !("dom" +ₗ #domRSet) in
    let: "rNode" := retired_list_pop_all ["rSet"] in
    rcu_domain_do_reclamation_loop ["rSet"; "rNode"; "g_epoch"].

(** guard *)
Definition rcu_guard_new : val :=
  λ: ["dom"],
    let: "bag" := !("dom" +ₗ #domLBag) in
    let: "slot" := slot_bag_acquire_slot ["bag"] in
    let: "guard" := new [ #guardSize] in
    "guard" +ₗ #guardSlot <- "slot";;
    "guard" +ₗ #guardDom <- "dom";;
    "guard".

Definition activate_loop : val :=
  rec: "loop" ["slot"; "dom"; "epoch"] :=
    slot_set ["slot"; "epoch"];;
    (* This fence transfers the observation of the local epoch e to try_advance's fence.
      Therefore, try_advance that comes after this fence cannot do e+1 → e+2. *)
    FenceSC;;
    let: "val_epoch" := !ʳˡˣ("dom" +ₗ #domGEpoch) in
    if: "val_epoch" = "epoch" then
      #☠
    else
      "loop" ["slot"; "dom"; "val_epoch"].

Definition rcu_guard_activate : val :=
  λ: ["guard"],
    let: "slot" := !("guard" +ₗ #guardSlot) in
    let: "dom" := !("guard" +ₗ #guardDom) in
    let: "epoch" := !ʳˡˣ("dom" +ₗ #domGEpoch) in
    activate_loop ["slot"; "dom"; "epoch"].

Definition rcu_guard_deactivate : val :=
  λ: ["guard"],
    let: "slot" := !("guard" +ₗ #guardSlot) in
    slot_unset ["slot"].

Definition rcu_guard_drop : val :=
  λ: ["guard"],
    let: "slot" := !("guard" +ₗ #guardSlot) in
    slot_unset ["slot"];;
    (* slot_drop ["slot"];; *)
    delete [ #guardSize; "guard"].

Definition rcu_domain_retire : val :=
  λ: ["dom"; "ptr"; "size"],
    let: "guard" := rcu_guard_new ["dom"] in
    rcu_guard_activate ["guard"];;
    let: "rSet" := !("dom" +ₗ #domRSet) in
    let: "slot" := !("guard" +ₗ #guardSlot) in
    (* TODO: this ordering can be further relaxed. *)
    let: "epoch" := !ᵃᶜ("slot" +ₗ #slotValue) in
    let: "rNode" := retired_node_new ["ptr"; "size"; "epoch"] in
    retired_list_push ["rSet"; "rNode"];;
    rcu_guard_drop ["guard"].
