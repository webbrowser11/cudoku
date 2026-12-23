
% ============================================
% RANDOM SUDOKU GENERATOR
% ============================================

num(1..9).
row(1..9).
col(1..9).

% Generate a complete valid grid
1 { val(R,C,N) : num(N) } 1 :-
    row(R), col(C).

% Row constraints
:- val(R,C1,N), val(R,C2,N), C1 < C2.

% Column constraints
:- val(R1,C,N), val(R2,C,N), R1 < R2.

% Box constraints
:- val(R1,C1,N), val(R2,C2,N),
   R1 < R2,
   (R1-1)/3 = (R2-1)/3,
   (C1-1)/3 = (C2-1)/3.

% Randomly select clues
{ clue(R,C) } :-
    row(R), col(C).

% Random clue count between 24 and 40
:- #count { R,C : clue(R,C) } < 24.
:- #count { R,C : clue(R,C) } > 40.

% Output
in(R,C,N) :-
    clue(R,C),
    val(R,C,N).

#show in/3.
