const hre=require('hardhat'); const fs=require('fs');
async function main(){const c=await hre.ethers.deployContract('LoanDecision'); await c.waitForDeployment();const r=await c.deploymentTransaction().wait();const a=await hre.artifacts.readArtifact('LoanDecision');fs.writeFileSync('deployment.json',JSON.stringify({address:await c.getAddress(),chainId:Number((await hre.ethers.provider.getNetwork()).chainId),transactionHash:r.hash,abi:a.abi},null,2));console.log('Contract:',await c.getAddress());}
main().catch(e=>{console.error(e);process.exitCode=1;});
