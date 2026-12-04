// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
contract LoanDecision {
    address public immutable owner;
    mapping(address => bool) public authorized;
    struct Record {bool exists; uint8 risk; uint8 decision; bytes32 modelHash; bytes32 digest;}
    mapping(bytes32 => Record) private records;
    event DecisionRecorded(bytes32 indexed id, uint8 risk, uint8 decision, bytes32 modelHash, bytes32 digest);
    constructor() {owner=msg.sender; authorized[msg.sender]=true;}
    function setAuthorized(address who, bool allowed) external {require(msg.sender==owner,"owner only"); authorized[who]=allowed;}
    function record(bytes32 id,uint8 risk,bytes32 modelHash,bytes32 digest) external {
        require(authorized[msg.sender],"not authorized"); require(risk<=2,"invalid risk"); require(id!=bytes32(0) && modelHash!=bytes32(0) && digest!=bytes32(0),"empty input"); require(!records[id].exists,"duplicate");
        records[id]=Record(true,risk,risk,modelHash,digest); emit DecisionRecorded(id,risk,risk,modelHash,digest);
    }
    function get(bytes32 id) external view returns(Record memory) {require(records[id].exists,"not found"); return records[id];}
}
