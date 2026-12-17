const { customAlphabet } = require("nanoid");

const voteIdGen = customAlphabet("ABCDEFGHJKLMNPQRSTUVWXYZ23456789", 8);
const tokenGen = customAlphabet("abcdefghijklmnopqrstuvwxyz0123456789", 16);
const optionIdGen = customAlphabet("abcdefghijklmnopqrstuvwxyz0123456789", 10);
const recordIdGen = customAlphabet("abcdefghijklmnopqrstuvwxyz0123456789", 12);

function newVoteId() {
  return `V${voteIdGen()}`;
}

function newShareToken() {
  return tokenGen();
}

function newOptionId() {
  return `O${optionIdGen()}`;
}

function newRecordId() {
  return `R${recordIdGen()}`;
}

function newItemId() {
  return `I${recordIdGen()}`;
}

module.exports = {
  newVoteId,
  newShareToken,
  newOptionId,
  newRecordId,
  newItemId
};
