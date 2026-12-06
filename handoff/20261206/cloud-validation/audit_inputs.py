"""Read-only cloud migration audit; never opens reserved-test examples."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import numpy as np

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def audit(root):
    entries = json.loads((root/'CLOUD_INPUT_MANIFEST.json').read_text())
    for e in entries:
        assert sha(root/e['path']) == e['sha256'], e['path']
    prep = root/'artifacts/release_20261112/next-experiment-preparation'
    plan_path = prep/'expanded-trajectory-split-plan.json'
    plan = json.loads(plan_path.read_text())
    planned = {s:{x['episode_index'] for x in rows} for s,rows in plan['splits'].items()}
    assert not (planned['train'] & planned['development'])
    assert not ((planned['train'] | planned['development']) & planned['reserved_test'])
    checkpoint = root/'audit_workspace/DFA-VLA/checkpoints/mobile_sam.pt'
    entrypoint = root/'tools/build_expanded_masks.py'
    report = {'utc':datetime.now(timezone.utc).isoformat(), 'machine':platform.node(),
              'manifest_files_verified':len(entries), 'splits':{},
              'reserved_test_examples_opened':False, 'new_paid_gpu_started':False}
    split_data = {}
    for split,n in [('train',256),('development',128)]:
        folder=root/'artifacts/labelled_subset_20261102/expanded_frames_v1'/split
        manifest=json.loads((folder/'manifest.json').read_text())
        masks=json.loads((folder/'mask-provenance.json').read_text())
        progress=json.loads((folder/'mask-progress.json').read_text())
        frames=manifest['frames']
        assert len(frames)==n==len(masks['frames'])
        assert masks['state']=='completed'
        assert manifest['plan_sha256']==sha(plan_path)
        assert masks['manifest_sha256']==sha(folder/'manifest.json')
        assert masks['entrypoint_sha256']==sha(entrypoint)
        assert masks['signature']==f'mobile:checkpoint_sha256={sha(checkpoint)}:pps=16:ppb=64:crop=0'
        assert sha(folder/'frames.npz')==manifest['frames_npz_sha256']
        assert set(f['episode_index'] for f in frames)==planned[split]
        assert set(Counter(f['episode_index'] for f in frames).values())=={8}
        counts=[]
        with np.load(folder/'frames.npz',allow_pickle=False) as data:
            assert data['images_224'].shape==(n,224,224,3)
            for i,(f,m) in enumerate(zip(frames,masks['frames'])):
                image=data['images_224'][i]
                image_sha=hashlib.sha256(image.tobytes()).hexdigest()
                assert i==f['frame_idx']==m['frame']
                assert image_sha==f['rgb224_sha256']==m['image_sha256']
                assert hashlib.sha256(data['raw_actions'][i].tobytes()).hexdigest()==f['raw_action_sha256']
                key=hashlib.sha256(masks['signature'].encode()+str(image.shape).encode('ascii')+image.tobytes()).hexdigest()
                assert key==m['cache_key']
                cache=folder/'proposal_cache'/key[:2]/(key+'.npz')
                assert sha(cache)==m['cache_sha256']
                with np.load(cache,allow_pickle=False) as c:
                    count=int(c['count']); counts.append(count)
                    assert count==m['proposal_count']
                    assert tuple(c['shape'])==(224,224)
                    assert c['packed'].shape==(count,6272)
                    assert c['packed'].dtype==np.uint8
                    assert c['iou'].shape==c['stability'].shape==(count,)
                    assert np.isfinite(c['iou']).all() and np.isfinite(c['stability']).all()
                    unpacked=np.unpackbits(c['packed'],axis=1,count=224*224)
                    assert unpacked.shape==(count,224*224)
            targets=data['norm_actions'].astype('float64')
            assert targets.shape==(n,7) and np.isfinite(targets).all()
            split_data[split]=(frames,targets)
        report['splits'][split]={'frames_verified':n,'trajectories':len(planned[split]),
            'mask_provenance_state':masks['state'],'stale_progress_state':progress['state'],
            'proposal_count_min':min(counts),'proposal_count_max':max(counts),
            'feature_files_present':len(list((folder/'features').glob('*.npz')))}
        print(f'{split}: verified {n} images, actions and complete segmentation caches',flush=True)
    # Recheck archived baseline metrics against saved predictions and current labels.
    # No refitting, selection, or hyperparameter tuning is performed here.
    baselines=json.loads((prep/'expanded-nonvisual-baselines.json').read_text())
    devframes,y=split_data['development']
    episodes=np.array([f['episode_index'] for f in devframes])
    report['archived_baseline_readback']=[]
    for row in baselines['rows']:
        predictions=np.array(row['predictions'])
        assert predictions.shape==y.shape and np.isfinite(predictions).all()
        error=(predictions-y)**2
        per=[(error[episodes==e,:6].mean(),error[episodes==e,6].mean()) for e in sorted(set(episodes))]
        metrics=np.mean(per,axis=0)
        assert np.allclose(metrics,[row['macro_six_dim_mse'],row['macro_gripper_mse']],rtol=0,atol=1e-12)
        report['archived_baseline_readback'].append({'condition':row['condition'],
            'macro_six_dim_mse':float(metrics[0]),'macro_gripper_mse':float(metrics[1]),
            'status':'saved_predictions_and_metrics_verified; not a new refit'})
    report['feature_extraction_status']='not_started: model checkpoint shard absent; original entrypoint requires CUDA'
    return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if a.out.exists(): raise FileExistsError(a.out)
    result=audit(a.root)
    with a.out.open('x') as f:
        json.dump(result,f,indent=2,allow_nan=False);f.write('\n');f.flush()
        import os
        os.fsync(f.fileno())
    print(json.dumps(result,indent=2),flush=True)
